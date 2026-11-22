"""Record one contract v1 trace: Green walks in the street slice, is pushed and falls."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path

from green_city.assets.pack import write_city_assets
from green_city.street_slice import LAYOUT_PATH, PROFILES, apply_city_scene, load_layout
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


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=PROFILES, default='detailed')
    parser.add_argument('--seed', type=int, default=17)
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    if args.profile != 'detailed':
        parser.error('Contract v1 needs 1 ms physics, use the detailed profile')
    from green_diagnostic.run import diagnostic_kit_args
    args.kit_args = diagnostic_kit_args(1, args.kit_args)
    layout = load_layout()
    profile = layout['profiles'][args.profile]
    import green_locomotion.wbc_task as wbc_task
    from green_locomotion.actuator_profile import enable_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile
    enable_profile(wbc_task, 'real-v1', load_sim_profile(profile['sim_profile'])['dt'])
    from green_locomotion.wbc_policy import NativeGreenWBC
    import torch
    import warp as wp
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs, cfg.seed = 1, args.seed
    apply_sim_profile(cfg, profile['sim_profile'])
    cfg.episode_length_s = LIMIT * .02 + 2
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

            def traced_step(*step_args, **step_kwargs):
                position = wp.to_torch(robot.root_view.get_dof_positions())[0, joint_ids].cpu().numpy()
                velocity = wp.to_torch(robot.root_view.get_dof_velocities())[0, joint_ids].cpu().numpy()
                torque = drive.applied_effort[0].detach().cpu().numpy()
                force = sensor.data.net_normal_forces_w_history.torch[0, 0, feet].norm(dim=-1).cpu().numpy()
                velocity, torque = [round(float(v), 5) for v in velocity], [round(float(v), 5) for v in torque]
                recorder.add(dict(physics_step=counter[0], sim_time_s=round(counter[0] * .001, 6), sample='physics', task_phase=phase[0],
                                  joint_pos=round_list(position), joint_vel=velocity, command=round_list(policy.last_targets[0, command_ids]),
                                  applied_torque=torque, torque_saturated=[abs(t) >= .99 * float(e) for t, e in zip(torque, efforts)],
                                  speed_saturated=[abs(v) >= .99 * float(s) for v, s in zip(velocity, speeds)],
                                  mechanical_power=[round(t * v, 5) for t, v in zip(torque, velocity)], contact_force=round_list(force, 3),
                                  imu_gravity=round_list(robot.data.projected_gravity_b.torch[0]), imu_ang_vel=round_list(robot.data.root_ang_vel_b.torch[0]),
                                  base_pos=round_list(robot.data.root_pos_w.torch[0]), foot_pos=round_list(robot.data.body_pos_w.torch[0, foot_bodies].flatten())))
                for kind in contact.update(force.tolist()):
                    recorder.mark(kind)
                counter[0] += 1
                return original_step(*step_args, **step_kwargs)

            def push(value):
                forces = torch.tensor([[[0., value, 0.]]], device=env.device)
                robot.permanent_wrench_composer.set_forces_and_torques_index(forces=forces, torques=torch.zeros_like(forces), body_ids=[torso], env_ids=ids, is_global=True)

            env.sim.step = traced_step
            fall_at = None
            with torch.inference_mode():
                for control in range(LIMIT):
                    walking = control >= STAND
                    phase[0] = 'push' if STAND + WALK <= control < STAND + WALK + PUSH_CONTROLS else 'after_push' if control >= STAND + WALK else 'walk' if walking else 'stand'
                    if control == STAND + WALK:
                        push(PUSH_NS / (PUSH_CONTROLS * env.step_dt))
                    if control == STAND + WALK + PUSH_CONTROLS:
                        push(0.)
                    policy.command({'lin_vel_x': .5 if walking else 0., 'ang_vel_z': 0.})
                    env.step(policy.action(env))
                    if fall_at is None and env.green_forward_runs[0].report()['fallen']:
                        fall_at = control
                        recorder.mark('fall')
                    if fall_at is not None and control >= fall_at + AFTER_FALL:
                        break
            mass = float(robot.data.body_mass.torch[0].sum())
            parameters = scene_parameters(layout, profile) + [
                dict(name='robot_mass', value=mass, unit='kg', source='simulator body masses', status='measured', method='sum of body masses', environment='Isaac Sim'),
                dict(name='physics_dt', value=cfg.sim.dt, unit='s', source='configs/green_sim_profiles.json', status='measured', method='simulation setting', environment='Isaac Sim')]
            parameters += [dict(name=f'{name}_effort_limit', value=float(e), unit='N*m', source='real-v1 profile', status='assumed') for name, e in zip(names, efforts)]
            parameters += [dict(name=f'{name}_speed_limit', value=float(s), unit='rad/s', source='real-v1 profile', status='assumed') for name, s in zip(names, speeds)]
            components = dict(schema=SCHEMA, scene=f"{layout['name']}:{hashlib.sha256(LAYOUT_PATH.read_bytes()).hexdigest()[:16]}",
                              robot='green-usd:de8638ac872e09a2', controller='green-wbc:2de5f4908730bd5a',
                              simulator=f"isaacsim-{importlib.metadata.version('isaacsim')}")
            meta, rows = recorder.finish(dict(episode_id=f'city-fall-s{args.seed}', env_id=0, seed=args.seed, joints=names, components=components,
                                              parameters=parameters, unavailable_channels=['imu_linear_acceleration']))
            write_trace('trace.jsonl.gz', meta, rows)
            loaded_meta, loaded = read_trace('trace.jsonl.gz')
            errors = validate_trace(loaded_meta, loaded)
            kinds = [event['kind'] for event in meta['events']]
            report.update(valid=not errors, errors=errors[:10], records=len(rows), physics_steps=counter[0], fall_control=fall_at,
                          events={kind: kinds.count(kind) for kind in sorted(set(kinds))}, components=components,
                          trace_sha256=hashlib.sha256(Path('trace.jsonl.gz').read_bytes()).hexdigest())
        except Exception as error:
            report['execution_error'] = repr(error)
        finally:
            env.sim.step = original_step
            Path('result.json').write_text(json.dumps(report, indent=1) + '\n')
            env.close()


if __name__ == '__main__':
    main()
