"""Record a contract v1 trace of a push test or a trained curb approach."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path

from green_city.assets.pack import write_city_assets
from green_city.curb import (APPROACH_M, APPROACH_SPEED_M_S, CurbApproach, attach_curb_actor,
                             curb_ground, curb_start, foot_box_vertices, guard_root_writes)
from green_city.episode import EPISODE, evaluate_episode
from green_city.street_slice import ASSETS_PATH, LAYOUT_PATH, PROFILES, apply_city_scene, load_layout
from green_telemetry.contract import SCHEMA, TraceRecorder, read_trace, validate_trace, write_trace

STAND, WALK, AFTER_FALL, LIMIT = 100, 150, 5, 500
PUSH_NS, PUSH_CONTROLS = 200., 5
CONTACT_ON_N, CONTACT_OFF_N = 20., 5.
CONTACT_HOLD_STEPS = 10


def round_list(values, digits=5):
    return [round(float(value), digits) for value in values]


class ContactEvents:
    """Report a foot transition only after it holds for a full debounce interval."""

    def __init__(self, feet=2, hold_steps=CONTACT_HOLD_STEPS):
        self.state, self.pending, self.hold_steps = [False] * feet, [0] * feet, hold_steps

    def update(self, forces):
        events = []
        for index, force in enumerate(forces):
            changing = force <= CONTACT_OFF_N if self.state[index] else force >= CONTACT_ON_N
            self.pending[index] = self.pending[index] + 1 if changing else 0
            if self.pending[index] >= self.hold_steps:
                self.state[index], self.pending[index] = not self.state[index], 0
                events.append('contact_on' if self.state[index] else 'contact_off')
        return events


def scene_parameters(layout, profile):
    rows = [dict(name=f'{name}_mass', value=layout[name]['mass_kg'], unit='kg', source='configs/green_city_slice.json', status='assumed')
            for name in ('bin', 'cart', 'curb_probe', 'door')]
    rows += [dict(name=f'{name}_friction', value=layout[name]['friction'], unit='1', source='configs/green_city_slice.json', status='assumed')
             for name in ('bin', 'cart', 'curb_probe')]
    rows += [dict(name='door_damping', value=layout['door']['damping'], unit='N*m*s/rad', source='configs/green_city_slice.json', status='assumed'),
             dict(name='contact_offset', value=profile['contact_offset_m'], unit='m', source='configs/green_city_slice.json', status='assumed'),
             dict(name='curb_height', value=layout['route']['curb_height_m'], unit='m', source='configs/green_city_slice.json', status='measured',
                  method='scene geometry', environment='simulation')]
    return rows


def asset_parameters():
    models = json.loads(ASSETS_PATH.read_text())['models']
    return [dict(name=f'{name}_mass', value=model['mass_kg'], unit='kg', source='configs/green_city_assets.json', status='assumed')
            for name, model in models.items() if 'mass_kg' in model]


def actuator_parameters(profile):
    source = 'configs/green_actuator_profiles.json'
    rows = [dict(name='action_delay', value=profile['action_delay_steps'], unit='ms', source=source, status='assumed'),
            dict(name='full_torque_speed_fraction', value=profile['full_torque_speed_fraction'], unit='1', source=source, status='assumed'),
            dict(name='continuous_torque_fraction', value=profile['continuous_torque_fraction'], unit='1', source=source, status='assumed'),
            dict(name='bus_power_limit', value=profile['bus_power_limit_w'], unit='W', source=source, status='assumed')]
    units = {'dof_pos': 'rad', 'dof_vel': 'rad/s', 'base_ang_vel': 'rad/s', 'projected_gravity': '1'}
    return rows + [dict(name=f'sensor_noise_{name}', value=value, unit=units[name], source=source, status='assumed')
                   for name, value in profile['sensor_noise'].items()]


def simulation_parameters(cfg):
    method = dict(status='measured', method='value applied to the simulation config', environment='Isaac Sim')
    source = 'simulation config'
    rows = [dict(name='gravity_z', value=cfg.sim.gravity[2], unit='m/s^2', source=source, **method),
            dict(name='control_period', value=cfg.sim.dt * cfg.decimation, unit='s', source=source, **method)]
    position, velocity = cfg.green_solver_iterations
    return rows + [dict(name='solver_position_iterations', value=position, unit='1', source=source, **method),
                   dict(name='solver_velocity_iterations', value=velocity, unit='1', source=source, **method)]


def drive_parameters(names, drive):
    fields = (('stiffness', 'N*m/rad'), ('damping', 'N*m*s/rad'), ('coulomb', 'N*m'), ('viscous', 'N*m*s/rad'))
    rows = []
    for field, unit in fields:
        values = getattr(drive, field)[0].detach().cpu().tolist()
        rows += [dict(name=f'{name}_{field}', value=float(value), unit=unit, source='frozen WBC config and Green motor table', status='assumed')
                 for name, value in zip(names, values)]
    return rows


def contact_material_parameters(robot):
    """Read the friction PhysX actually applies to the robot shapes."""
    import torch
    import warp as wp
    values = robot.root_view.get_material_properties()
    values = wp.to_torch(values) if isinstance(values, wp.array) else torch.as_tensor(values)
    values = values.reshape(-1, 3)
    method = dict(status='measured', method='mean of PhysX shape materials', environment='Isaac Sim', source='simulator')
    return [dict(name='robot_static_friction', value=float(values[:, 0].mean()), unit='1', **method),
            dict(name='robot_dynamic_friction', value=float(values[:, 1].mean()), unit='1', **method),
            dict(name='robot_restitution', value=float(values[:, 2].mean()), unit='1', **method)]


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=PROFILES, default='detailed')
    parser.add_argument('--seed', type=int, default=17)
    controller = parser.add_mutually_exclusive_group()
    controller.add_argument('--curb-policy', type=Path, help='Evaluate the city curb with a trained unified.pt export')
    controller.add_argument('--curb-residual', type=Path, help='Evaluate the city curb with a trained terrain residual')
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    checkpoint = args.curb_policy or args.curb_residual
    if checkpoint is not None:
        checkpoint = checkpoint.resolve()
        if not checkpoint.is_file():
            parser.error('The curb checkpoint must be a file')
    if args.profile != 'detailed':
        parser.error('Contract v1 needs 1 ms physics, use the detailed profile')
    from green_diagnostic.run import diagnostic_kit_args
    args.kit_args = diagnostic_kit_args(1, args.kit_args)
    layout = load_layout()
    limit = LIMIT
    if checkpoint is not None:
        layout = curb_start(layout)
        limit = round(EPISODE['timeout_s'] / .02) + 2
    profile = layout['profiles'][args.profile]
    import green_locomotion.wbc_task as wbc_task
    from green_locomotion.actuator_profile import attach_sensor_noise, enable_profile, load_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile
    actuator_profile = enable_profile(wbc_task, 'real-v1', load_sim_profile(profile['sim_profile'])['dt'])
    from green_locomotion.wbc_policy import NativeGreenWBC
    import torch
    import warp as wp
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs, cfg.seed = 1, args.seed
    apply_sim_profile(cfg, profile['sim_profile'])
    cfg.episode_length_s = limit * .02 + 2
    report = {'schema': SCHEMA, 'profile': args.profile, 'seed': args.seed, 'execution_error': None, 'source': 'Isaac simulation, not hardware'}
    with launch_simulation(cfg, args):
        asset_root = Path('city-assets').resolve()
        write_city_assets(asset_root, layout)
        apply_city_scene(cfg, layout, args.profile, asset_root)
        env = wbc_task.make_env(cfg)
        original_step = env.sim.step
        try:
            robot = env.scene['robot']
            ids = torch.tensor([0], device=env.device)
            env.reset(env_ids=ids, seed=args.seed)
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
            curb = None
            if checkpoint is not None:
                from green_arena.inputs import PINS, USD, load_inputs
                curb = CurbApproach(layout, foot_box_vertices(load_inputs()))
                if args.curb_residual:
                    from green_locomotion.terrain_residual import attach_terrain_residual
                    attach_terrain_residual(env, policy, checkpoint, curb_ground(layout, missing=0.))
                    checkpoint_sha = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
                else:
                    checkpoint_sha = attach_curb_actor(policy, env, checkpoint, layout)
                attach_sensor_noise(policy, actuator_profile, args.seed)
                if robot.is_fixed_base or cfg.sim.gravity[2] >= 0.:
                    raise ValueError('The curb requires a free base and active gravity')
                guard_root_writes(robot)
            drive = robot.actuators['green_wbc']
            joint_ids = torch.as_tensor(drive.joint_indices, device=env.device, dtype=torch.long)
            names = [robot.joint_names[i] for i in joint_ids.tolist()]
            command_ids = [policy.leaders.index(name) for name in names]
            efforts = robot.data.joint_effort_limits.torch[0, joint_ids].cpu().numpy()
            speeds = robot.data.joint_vel_limits.torch[0, joint_ids].cpu().numpy()
            sensor = env.scene.sensors['contact_forces']
            feet = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)[0]
            torso = robot.body_names.index('torso')
            foot_bodies = robot.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)[0]
            recorder, contact, counter, phase = TraceRecorder(), ContactEvents(), [0], ['stand']
            fall_at = None

            def traced_step(*step_args, **step_kwargs):
                nonlocal fall_at
                position = wp.to_torch(robot.root_view.get_dof_positions())[0, joint_ids].cpu().numpy()
                velocity = wp.to_torch(robot.root_view.get_dof_velocities())[0, joint_ids].cpu().numpy()
                torque = drive.applied_effort[0].detach().cpu().numpy()
                force = sensor.data.net_normal_forces_w_history.torch[0, 0, feet].norm(dim=-1).cpu().numpy()
                time_s = round(counter[0] * .001, 6)
                base_pos = robot.data.root_pos_w.torch[0]
                imu_gravity = robot.data.projected_gravity_b.torch[0]
                fell_now = False
                if curb is not None:
                    feet_pose = robot.data.body_link_pose_w.torch[0, foot_bodies].cpu().numpy()
                    fell_now = curb.sample(time_s, feet_pose, float(base_pos[2]), float(imu_gravity[2]))
                    foot_pos = feet_pose[:, :3].flatten()
                else:
                    foot_pos = robot.data.body_pos_w.torch[0, foot_bodies].flatten()
                velocity, torque = [round(float(v), 5) for v in velocity], [round(float(v), 5) for v in torque]
                task_phase = 'after_fall' if curb is not None and curb.fall_time_s is not None else phase[0]
                recorder.add(dict(physics_step=counter[0], sim_time_s=time_s, sample='physics', task_phase=task_phase,
                                  joint_pos=round_list(position), joint_vel=velocity, command=round_list(policy.last_targets[0, command_ids]),
                                  applied_torque=torque, torque_saturated=[abs(t) >= .99 * float(e) for t, e in zip(torque, efforts)],
                                  speed_saturated=[abs(v) >= .99 * float(s) for v, s in zip(velocity, speeds)],
                                  mechanical_power=[round(t * v, 5) for t, v in zip(torque, velocity)], contact_force=round_list(force, 3),
                                  imu_gravity=round_list(imu_gravity), imu_ang_vel=round_list(robot.data.root_ang_vel_b.torch[0]),
                                  base_pos=round_list(base_pos), foot_pos=round_list(foot_pos)))
                if fell_now:
                    fall_at = counter[0] // cfg.decimation
                    recorder.mark('fall')
                for kind in contact.update(force.tolist()):
                    recorder.mark(kind)
                counter[0] += 1
                return original_step(*step_args, **step_kwargs)

            def push(value):
                forces = torch.tensor([[[0., value, 0.]]], device=env.device)
                robot.permanent_wrench_composer.set_forces_and_torques_index(forces=forces, torques=torch.zeros_like(forces), body_ids=[torso], env_ids=ids, is_global=True)

            env.sim.step = traced_step
            with torch.inference_mode():
                for control in range(limit):
                    walking = control >= STAND
                    if curb is None:
                        phase[0] = 'push' if STAND + WALK <= control < STAND + WALK + PUSH_CONTROLS else 'after_push' if control >= STAND + WALK else 'walk' if walking else 'stand'
                        if control == STAND + WALK:
                            push(PUSH_NS / (PUSH_CONTROLS * env.step_dt))
                        if control == STAND + WALK + PUSH_CONTROLS:
                            push(0.)
                        policy.command({'lin_vel_x': .5 if walking else 0., 'ang_vel_z': 0.})
                    else:
                        now = control * env.step_dt
                        pose = robot.data.root_pose_w.torch[0].cpu().numpy()
                        policy.command(curb.command(pose, now, walking))
                        phase[0] = 'hold' if curb.stopped_at is not None else 'walk' if walking else 'stand'
                    env.step(policy.action(env))
                    fallen = env.green_forward_runs[0].fallen
                    if curb is None and fall_at is None and fallen:
                        fall_at = control
                        recorder.mark('fall')
                    if fall_at is not None and control >= fall_at + AFTER_FALL:
                        break
                    if curb is not None and fall_at is None and not fallen:
                        row = recorder.records[counter[0] - cfg.decimation]
                        if curb.hold_complete(row, layout):
                            break
            mass = float(robot.data.body_mass.torch[0].sum())
            parameters = scene_parameters(layout, profile) + asset_parameters() + actuator_parameters(load_profile('real-v1')) + simulation_parameters(cfg) + drive_parameters(names, drive) + contact_material_parameters(robot) + [
                dict(name='robot_mass', value=mass, unit='kg', source='simulator body masses', status='measured', method='sum of body masses', environment='Isaac Sim'),
                dict(name='physics_dt', value=cfg.sim.dt, unit='s', source='configs/green_sim_profiles.json', status='measured', method='simulation setting', environment='Isaac Sim')]
            parameters += [dict(name=f'{name}_effort_limit', value=float(e), unit='N*m', source='real-v1 profile', status='assumed') for name, e in zip(names, efforts)]
            parameters += [dict(name=f'{name}_speed_limit', value=float(s), unit='rad/s', source='real-v1 profile', status='assumed') for name, s in zip(names, speeds)]
            components = dict(schema=SCHEMA, scene=f"{layout['name']}:{hashlib.sha256(LAYOUT_PATH.read_bytes()).hexdigest()[:16]}",
                              robot='green-usd:de8638ac872e09a2', controller='green-wbc:2de5f4908730bd5a',
                              simulator=f"isaacsim-{importlib.metadata.version('isaacsim')}")
            episode_id = f'city-fall-s{args.seed}'
            metadata = {}
            if curb is not None:
                components['robot'] = f'green-usd:{PINS[str(USD)]}'
                label = 'green-wbc+terrain-residual' if args.curb_residual else 'green-unified'
                components['controller'] = f'{label}:{checkpoint_sha}'
                episode_id = f'city-curb-s{args.seed}'
                metadata.update(external_support=False, base_writes_after_init=0, city_start_xy=layout['start_xy'])
            meta, rows = recorder.finish(dict(episode_id=episode_id, env_id=0, seed=args.seed, joints=names, components=components,
                                              parameters=parameters, unavailable_channels=['imu_linear_acceleration', 'surface_material_per_contact'],
                                              **metadata))
            write_trace('trace.jsonl.gz', meta, rows)
            loaded_meta, loaded = read_trace('trace.jsonl.gz')
            errors = validate_trace(loaded_meta, loaded)
            kinds = [event['kind'] for event in meta['events']]
            report.update(valid=not errors, errors=errors[:10], records=len(rows), physics_steps=counter[0], fall_control=fall_at,
                          events={kind: kinds.count(kind) for kind in sorted(set(kinds))}, components=components,
                          trace_sha256=hashlib.sha256(Path('trace.jsonl.gz').read_bytes()).hexdigest())
            if curb is not None:
                verdict = evaluate_episode(loaded_meta, loaded, layout)
                approach = [row for row in loaded if row['task_phase'] != 'after_fall']
                report['curb'] = dict(checkpoint=str(checkpoint), checkpoint_sha256=checkpoint_sha,
                                      start_xy=layout['start_xy'], approach_m=APPROACH_M,
                                      commanded_speed_m_s=APPROACH_SPEED_M_S, final_base_pos_m=approach[-1]['base_pos'],
                                      max_base_x_m=max(row['base_pos'][0] for row in approach), **curb.metrics(), **verdict)
                Path('edge-clearance.json').write_text(json.dumps(curb.samples, indent=1) + '\n')
                print('GREEN_CURB_RESULT', json.dumps(report['curb']), flush=True)
        except Exception as error:
            report['execution_error'] = repr(error)
        finally:
            env.sim.step = original_step
            Path('result.json').write_text(json.dumps(report, indent=1) + '\n')
            env.close()
    return int(bool(report['execution_error'] or not report.get('valid')))


if __name__ == '__main__':
    raise SystemExit(main())
