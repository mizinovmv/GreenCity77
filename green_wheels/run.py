"""Bounded native diagnostic. Wheel effort commands are probes, never an RL result."""
import argparse
import json
import os
from pathlib import Path


def save(name, value):
    Path(name).write_text(json.dumps(value, indent=2, default=str) + '\n')


def main():
    from isaaclab.app import AppLauncher
    parser = argparse.ArgumentParser()
    AppLauncher.add_app_launcher_args(parser)
    parser.add_argument('--num_envs', type=int, choices=(1, 2), default=2)
    parser.add_argument('--steps', type=int, default=2400)
    parser.add_argument('--native_video', action='store_true')
    parser.add_argument('--initial_x', type=float, default=0.,
                        help='Pre-physics translation for matched world-position diagnostics')
    parser.add_argument('--ground', choices=('box', 'plane'), default='plane',
                        help='Native flat support; box retained only to reproduce the failed contact diagnostic')
    args = parser.parse_args()
    if not 200 <= args.steps <= 5000:
        raise ValueError('Bounded bench requires 200..5000 steps')
    if args.native_video:
        args.enable_cameras = True
    from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext
    with SimulationAppContext(args):
        import torch
        import isaaclab.sim as sim
        from isaaclab.assets import ArticulationCfg, AssetBaseCfg
        from isaaclab.sensors import ContactSensorCfg
        from isaaclab.utils import configclass
        from isaaclab_arena.scene.scene import Scene
        from isaaclab_arena.environments.isaaclab_arena_environment import IsaacLabArenaEnvironment
        from isaaclab_arena.environments.arena_env_builder import ArenaEnvBuilder
        from isaaclab_arena.environments.arena_env_builder_cfg import ArenaEnvBuilderCfg
        from green_arena.embodiment import GreenChallengeEmbodiment
        from green_diagnostic.run import guard_root
        from green_diagnostic.isolation import collision_radii
        from .model import spawn_wheels, spawn_bench
        from .actuator import WheelMotorCfg
        from .motor import Motor, load_profile, audit_ankles
        from .diagnostic import rolling_mask, rolling_pass
        p = load_profile(os.environ['GREEN_WHEEL_PROFILE'])
        motor = Motor(p['stall_nm'], p['no_load_rad_s'])
        drive = WheelMotorCfg(joint_names_expr=['.*wheel_joint'], stiffness=0., damping=0.,
            actuator_effort_limit=p['stall_nm'], joint_effort_limit=p['stall_nm'],
            actuator_velocity_limit=p['no_load_rad_s'], joint_velocity_limit=p['no_load_rad_s'])
        embodiment = GreenChallengeEmbodiment()
        save("stock-ankles.json", audit_ankles(embodiment.source))
        embodiment.action_config.joints.scale = 1.
        embodiment.action_config.joints.use_default_offset = False
        cfg_robot = embodiment.scene_config.robot
        cfg_robot.spawn.func = spawn_wheels
        import math
        if not math.isfinite(args.initial_x) or abs(args.initial_x) > 25.:
            raise ValueError('Initial diagnostic translation must be finite and within 25 m')
        cfg_robot.init_state.pos = (args.initial_x, 0., p['root_height_m'])
        cfg_robot.init_state.joint_pos.update(left_wheel_joint=0., right_wheel_joint=0.)
        for name, actuator in cfg_robot.actuators.items():
            actuator.effort_limit_sim, actuator.velocity_limit_sim = 30., 6.
            if any(part in name for part in ('hip', 'knee', 'ankle')):
                actuator.effort_limit_sim = 120. if 'ankle' not in name else 60.
                if actuator.stiffness:
                    actuator.stiffness, actuator.damping = 1000., 50.
        cfg_robot.actuators['wheel_motor'] = drive

        @configclass
        class SceneCfg:
            ground = AssetBaseCfg(prim_path='/World/Ground', collision_group=-1,
                spawn=sim.CuboidCfg(size=(200., 200., .1), collision_props=sim.CollisionPropertiesCfg()),
                init_state=AssetBaseCfg.InitialStateCfg(pos=(0., 0., -.05)))
            sky_light = AssetBaseCfg(prim_path='/World/Light', spawn=sim.DomeLightCfg(intensity=1000.))
            left_contact = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/Robot/left_wheel', update_period=0.)
            right_contact = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/Robot/right_wheel', update_period=0.)
            bench = ArticulationCfg(prim_path='{ENV_REGEX_NS}/Bench',
                spawn=sim.CuboidCfg(size=(.1, .1, .1), func=spawn_bench),
                init_state=ArticulationCfg.InitialStateCfg(pos=(4., 0., 1.)), actuators={'motor': drive.copy()})

        class BenchScene(Scene):
            def get_scene_cfg(self):
                cfg = SceneCfg()
                if args.ground == 'plane':
                    cfg.ground = AssetBaseCfg(prim_path='/World/Ground', collision_group=-1,
                        spawn=sim.GroundPlaneCfg(usd_path=os.environ['ISAACSIM_ASSET_ROOT'] +
                            '/Isaac/IsaacLab/Environments/Grid/default_ground_plane_checker_v1/default_ground_plane.usda',
                            physics_material=None))
                return cfg

        def configure(cfg):
            cfg.sim.dt, cfg.decimation, cfg.sim.render_interval = .001, 1, 20
            cfg.scene.replicate_physics = False
            cfg.scene.clone_in_fabric = False
            cfg.sim.use_newton_actuators = False
            if args.native_video:
                from green_presentation.profile import apply_profile
                profile = json.loads(Path(os.environ['GREEN_VIDEO_PROFILE']).read_text())
                profile['camera'].update(eye=[2.5, -3., 1.5], lookat=[0., 0., .3], window_width=960, window_height=720)
                apply_profile(cfg, profile, Path('video').resolve(), include_background=False)
                cfg.video_recorders[0].frame_stride = 20
                cfg.video_recorders[0].output_filename_prefix = 'green-wheels-DIAGNOSTIC-NOT-RL'
            return cfg

        arena = IsaacLabArenaEnvironment('green_wheel_motor_diagnostic', BenchScene(),
            embodiment=embodiment, env_cfg_callback=configure)
        env = ArenaEnvBuilder(arena, ArenaEnvBuilderCfg(num_envs=args.num_envs, env_spacing=25.,
            solve_relations=False, device=args.device)).make_registered().unwrapped
        report = {'scope': 'derived Green motor diagnostic; no trained balance/hardware claims',
                  'qa_accepted': False, 'independent_review_accepted': False, 'execution_error': None}
        try:
            env.reset()
            robot, bench = env.scene['robot'], env.scene['bench']
            assert (robot.num_bodies, robot.num_joints, robot.is_fixed_base) == (110, 55, False)
            assert bench.is_fixed_base and bench.num_joints == 1
            save('native-bench.json', {'scope': 'visible fixed axle bench ONLY, no Green support',
                'is_fixed_base': bench.is_fixed_base, 'body_names': bench.body_names,
                'buffers': {n: getattr(bench.data, n).torch.cpu().tolist() for n in
                    ('body_mass', 'body_inertia', 'body_com_pose_b', 'joint_effort_limits', 'joint_vel_limits')}})
            audit_model(robot, embodiment.source, p)
            radii, inventory = collision_radii(robot)
            save('colliders.json', inventory)
            wheel_ids, _ = robot.find_joints(['left_wheel_joint', 'right_wheel_joint'], preserve_order=True)
            body_ids, _ = robot.find_bodies(['left_wheel', 'right_wheel'], preserve_order=True)
            sensors = [env.scene[side+'_contact'] for side in ('left', 'right')]
            assert [s.body_names for s in sensors] == [['left_wheel'], ['right_wheel']]
            import warp as wp
            def native_values(value):
                return (value if isinstance(value, torch.Tensor) else wp.to_torch(value)).cpu().tolist()
            from isaaclab.sim.utils import get_current_stage
            from pxr import Usd, UsdPhysics
            save('contact-settings.json', {
                'wheel_native_materials': [native_values(s.body_physx_view.get_material_properties()) for s in sensors],
                'native_materials': native_values(robot.root_view.get_material_properties()),
                'native_contact_offsets': native_values(robot.root_view.get_contact_offsets()),
                'native_rest_offsets': native_values(robot.root_view.get_rest_offsets()),
                'collision_prims': {str(prim.GetPath()): {'type': prim.GetTypeName(),
                    'attributes': {a.GetName(): str(a.Get()) for a in prim.GetAttributes()
                        if a.GetName().startswith(('physics:', 'physxCollision:'))},
                    'materials': {r.GetName(): [str(p) for p in r.GetTargets()]
                        for r in prim.GetRelationships() if 'material' in r.GetName()}}
                    for prim in Usd.PrimRange.Stage(get_current_stage(), Usd.TraverseInstanceProxies())
                    if prim.HasAPI(UsdPhysics.CollisionAPI)}})
            if args.ground == 'plane':
                assert any(prim.GetTypeName() == 'Plane' and prim.HasAPI(UsdPhysics.CollisionAPI)
                    for prim in Usd.PrimRange(get_current_stage().GetPrimAtPath('/World/Ground'))), 'Native ground plane missing'
            def sensor_positions(sensor):
                value = sensor.body_physx_view.get_transforms()
                return value[:, :3] if isinstance(value, torch.Tensor) else wp.to_torch(value)[:, :3]
            contact_maps, contact_audit = [], []
            for sensor, body_id in zip(sensors, body_ids):
                observed = sensor_positions(sensor)
                expected_pos = robot.data.body_link_pos_w.torch[:, body_id]
                distance = torch.cdist(expected_pos, observed)
                mapping = distance.argmin(-1)
                assert len(set(mapping.cpu().tolist())) == args.num_envs and float(distance.min(-1).values.max()) < 1e-4, 'Contact view does not identify the wheel bodies'
                contact_maps.append(mapping)
                contact_audit.append({'paths': sensor.body_physx_view.prim_paths, 'sensor_positions': observed.cpu().tolist(),
                    'robot_positions': expected_pos.cpu().tolist(), 'sensor_index_for_robot_env': mapping.cpu().tolist()})
            save('contact-view-map.json', contact_audit)
            mimics = [(robot.joint_names.index(j.get('name')), robot.joint_names.index(j.find('mimic').get('joint')),
                       float(j.find('mimic').get('multiplier', 1)), float(j.find('mimic').get('offset', 0)))
                      for j in embodiment.source.findall('joint') if j.find('mimic') is not None]
            assert len(mimics) == 12
            peak_mimic = 0.
            methods = guard_root(robot)
            targets = robot.data.default_joint_pos.torch[:, [robot.joint_names.index(n) for n in embodiment.action_config.joints.joint_names]].clone()
            save('startup.json', {'env_origins': env.scene.env_origins.cpu().tolist(),
                'initial_x': args.initial_x, 'ground': args.ground, 'action_names': embodiment.action_config.joints.joint_names,
                'targets': targets.cpu().tolist(), 'joint_pos': robot.data.joint_pos.torch.cpu().tolist(),
                'joint_vel': robot.data.joint_vel.torch.cpu().tolist(),
                'root_state': robot.data.root_state_w.torch.cpu().tolist(),
                'body_link_pose': robot.data.body_link_pose_w.torch.cpu().tolist()})
            energy = torch.zeros((args.num_envs, 2), device=env.device)
            bench_energy = torch.zeros((args.num_envs, 1), device=env.device)
            rolling = torch.zeros((args.num_envs, 2), device=env.device, dtype=torch.int64)
            start = robot.data.root_pos_w.torch.clone()
            impulse_start = bench.data.joint_vel.torch.clone()
            native_motor = bench.actuators['motor']
            for speed in (0., 10., -10., 20., -20., 21., -21.):
                for command in (999., -999.):
                    value = native_motor._clip_effort(torch.full_like(impulse_start, command), torch.full_like(impulse_start, speed))
                    assert torch.allclose(value, torch.full_like(value, motor.limit(command, speed)))
            try:
                native_motor._clip_effort(torch.full_like(impulse_start, float('nan')), impulse_start)
            except ValueError:
                report['nonfinite_command_rejected'] = True
            else:
                raise AssertionError('Native motor accepted NaN')
            with Path('trace.jsonl').open('w') as trace, torch.inference_mode():
                for step in range(args.steps):
                    command = 2. if step < 500 else -1.
                    probe = .1 if step < 20 else (999. if step < 150 else -999.)
                    before = robot.data.joint_vel.torch[:, wheel_ids].clone()
                    bench_before = bench.data.joint_vel.torch.clone()
                    robot.set_joint_effort_target(torch.full_like(before, command), joint_ids=wheel_ids)
                    bench.set_joint_effort_target(torch.full_like(bench_before, probe))
                    env.step(targets)
                    applied = robot.data.applied_torque.torch[:, wheel_ids]
                    bench_applied = bench.data.applied_torque.torch
                    expected = torch.tensor([[motor.limit(command, float(v)) for v in row] for row in before], device=env.device)
                    assert torch.allclose(applied, expected, atol=1e-5), 'Wheel dispatch bypassed envelope'
                    expected_bench = torch.tensor([[motor.limit(probe, float(v)) for v in row] for row in bench_before], device=env.device)
                    assert torch.allclose(bench_applied, expected_bench, atol=1e-5), 'Bench dispatch bypassed envelope'
                    if step == 149:
                        assert bool(((bench.data.joint_vel.torch > 18.) & (bench.data.joint_vel.torch <= 20.001)).all()), 'Positive speed envelope response'
                    if step == 300:
                        assert bool((bench.data.joint_vel.torch < -18.).all()), 'Negative physical reversal failed'
                    if step == 19:
                        delta = bench.data.joint_vel.torch - impulse_start
                        analytic = .1 * .020 / (p['wheel_mass_kg'] * p['radius_m']**2 / 2)
                        report['impulse'] = {'measured_rad_s': delta.cpu().tolist(), 'analytic_rad_s': analytic}
                        assert torch.allclose(delta, torch.full_like(delta, analytic), rtol=.05, atol=.001)
                    q = robot.data.joint_pos.torch
                    mimic_error = max(float((q[:, f] - a*q[:, leader] - b).abs().max()) for f, leader, a, b in mimics)
                    peak_mimic = max(peak_mimic, mimic_error)
                    assert mimic_error < .05, 'Original mimic constraints diverged'
                    velocity = robot.data.body_link_vel_w.torch[:, body_ids]
                    from isaaclab.utils.math import quat_apply
                    axle_local = torch.zeros_like(velocity[:, :, :3])
                    axle_local[:, :, 1] = 1.
                    axle = quat_apply(robot.data.body_link_pose_w.torch[:, body_ids, 3:], axle_local)
                    down = torch.zeros_like(axle)
                    down[:, :, 2] = -1.
                    radial = down - (down * axle).sum(-1, keepdim=True) * axle
                    radial = radial / radial.norm(dim=-1, keepdim=True).clamp_min(1e-8) * p['radius_m']
                    # Lowest cylinder point, including the rim edge when axle tilts.
                    contact_offset = radial - .5 * p['width_m'] * torch.sign(axle[:, :, 2:]) * axle
                    slip = (velocity[:, :, :3] + torch.cross(velocity[:, :, 3:], contact_offset, dim=-1))[:, :, :2]
                    for sensor, mapping, body_id in zip(sensors, contact_maps, body_ids):
                        assert torch.allclose(sensor_positions(sensor)[mapping], robot.data.body_link_pos_w.torch[:, body_id], atol=1e-4), 'Contact identity changed'
                    force_vector = torch.stack([sensor.data.net_forces_w.torch[mapping, 0] for sensor, mapping in zip(sensors, contact_maps)], 1)
                    force = force_vector.norm(dim=-1)
                    speed = velocity[:, :, :2].norm(dim=-1)
                    slip_norm = slip.norm(dim=-1)
                    rolling += rolling_mask(force_vector, speed, slip_norm, axle[:, :, 2]).long()
                    power = applied * before
                    energy += power * env.step_dt
                    bench_power = bench_applied * bench_before
                    bench_energy += bench_power * env.step_dt
                    power_cap = p['stall_nm'] * p['no_load_rad_s'] / 4
                    assert bool((power <= power_cap + .001).all() & (bench_power <= power_cap + .001).all()), 'Motoring power exceeded envelope'
                    pos = robot.data.body_link_pos_w.torch
                    r = torch.as_tensor(radii, device=env.device)[None, :, None]
                    lower, upper = (pos-r).amin(1), (pos+r).amax(1)
                    if args.num_envs == 2:
                        assert bool(((lower[1] > upper[0]) | (lower[0] > upper[1])).any()), 'Environment envelopes overlap'
                    state = torch.cat((robot.data.root_state_w.torch, robot.data.joint_pos.torch, robot.data.joint_vel.torch), -1)
                    assert bool(torch.isfinite(state).all()), 'Nonfinite state'
                    trace.write(json.dumps({'step': step, 'mimic_error_rad': mimic_error, 'time_s': (step+1)*env.step_dt, 'command_nm': command,
                        'pre_speed_rad_s': before.cpu().tolist(), 'applied_nm': applied.cpu().tolist(),
                        'wheel_pose': robot.data.body_link_pose_w.torch[:, body_ids].cpu().tolist(), 'q_rad': robot.data.joint_pos.torch[:, wheel_ids].cpu().tolist(),
                        'speed_rad_s': robot.data.joint_vel.torch[:, wheel_ids].cpu().tolist(),
                        'power_w': power.cpu().tolist(), 'mechanical_energy_j': energy.cpu().tolist(),
                        'wheel_velocity_w': velocity.cpu().tolist(), 'axle_w': axle.cpu().tolist(), 'contact_offset_w': contact_offset.cpu().tolist(), 'slip_m_s': slip.cpu().tolist(), 'force_n': force.cpu().tolist(),
                        'force_vector_w_n': force_vector.cpu().tolist(),
                        'original_q_rad': q.cpu().tolist() if step < 120 else None,
                        'root_pose': robot.data.root_pose_w.torch.cpu().tolist(), 'bench_command_nm': probe,
                        'bench_pre_speed_rad_s': bench_before.cpu().tolist(), 'bench_power_w': bench_power.cpu().tolist(), 'bench_mechanical_energy_j': bench_energy.cpu().tolist(), 'bench_applied_nm': bench_applied.cpu().tolist(),
                        'bench_speed_rad_s': bench.data.joint_vel.torch.cpu().tolist()}) + '\n')
                    if bool(((robot.data.root_pos_w.torch[:, 2] < p['root_height_m'] - .3) |
                             (robot.data.projected_gravity_b.torch[:, 2] > -.6)).any()):
                        report['stopped_reason'] = 'untrained_height_or_tilt_stop'
                        break
            final_height = robot.data.root_pos_w.torch[:, 2].cpu().tolist()
            drop = (start[:, 2] - robot.data.root_pos_w.torch[:, 2]).cpu().tolist()
            fallen = ((robot.data.projected_gravity_b.torch[:, 2] > -.6) | (robot.data.root_pos_w.torch[:, 2] < p['root_height_m'] - .3)).cpu().tolist()
            assert all(value > .0001 for value in drop), 'No gravity response'
            def reset_snapshot():
                values = {owner + '_' + n: getattr(asset.data, n).torch.cpu().numpy().copy()
                    for owner, asset in (('robot', robot), ('bench', bench))
                    for n in ('root_state_w', 'joint_pos', 'joint_vel')}
                values.update(energy=energy.cpu().numpy().copy(), bench_energy=bench_energy.cpu().numpy().copy(),
                    rolling=rolling.cpu().numpy().copy(), actions=env.action_manager.action.cpu().numpy().copy(),
                    previous_actions=env.action_manager.prev_action.cpu().numpy().copy(),
                    counts=env.episode_length_buf.cpu().numpy().copy(), clock=env.common_step_counter)
                return values
            reset_before = reset_snapshot()
            for name, method in methods.items():
                setattr(robot, name, method)
            env.reset(env_ids=torch.tensor([0], device=env.device))
            energy[0] = 0.
            bench_energy[0] = 0.
            assert torch.allclose(robot.data.joint_pos.torch[0, wheel_ids], torch.zeros(2, device=env.device))
            from green_diagnostic.evidence import compare_neighbors
            reset_after = reset_snapshot()
            reset_result = compare_neighbors(reset_before, reset_after, 0)
            save('selected-reset.json', dict(reset_result,
                before={k: v.tolist() if hasattr(v, 'tolist') else v for k, v in reset_before.items()},
                after={k: v.tolist() if hasattr(v, 'tolist') else v for k, v in reset_after.items()}))
            assert reset_result['pass'], 'Selected reset changed neighbor state/actions/counters/work or global clock'
            from green_arena.inputs import load_inputs
            load_inputs()  # Recheck every pinned input/output after the native run.
            report.update(reset_isolation=True, finite=True, rolling_samples=rolling.cpu().tolist(),
                final_root_height_m=final_height, root_drop_m=drop, fallen=fallen,
                motor_dispatch=True, peak_mimic_rad=peak_mimic, steps=step+1, dt=env.step_dt,
                outcomes=[{'env': i, 'terminal': 'untrained_fall' if fall else
                    ('peer_fall_stop' if any(fallen) else 'step_budget'), 'observed_steps': step+1}
                    for i, fall in enumerate(fallen)],
                rolling_pass=rolling_pass(rolling.cpu().tolist()))
            assert report['rolling_pass'], 'No sustained measured loaded rolling; model acceptance incomplete'
        except Exception as error:
            report['execution_error'] = repr(error)
            raise
        finally:
            save('result.json', report)
            env.close()


def audit_model(robot, source, profile):
    """Native readback of original inertias/COM/limits plus the derived assembly."""
    import torch
    from isaaclab.utils.math import matrix_from_quat, quat_from_euler_xyz
    for link in source.findall('link'):
        inertial = link.find('inertial')
        if inertial is None:
            continue
        i = robot.body_names.index(link.get('name'))
        assert torch.allclose(robot.data.body_mass.torch[:, i], torch.full_like(robot.data.body_mass.torch[:, i], float(inertial.find('mass').get('value'))), rtol=1e-4)
        v = inertial.find('inertia').attrib
        tensor = torch.tensor([[float(v['i'+min(a,b)+max(a,b)]) for b in 'xyz'] for a in 'xyz'], device=robot.device)
        origin = inertial.find('origin')
        xyz = torch.tensor([float(x) for x in origin.get('xyz', '0 0 0').split()], device=robot.device)
        rpy = torch.tensor([float(x) for x in origin.get('rpy', '0 0 0').split()], device=robot.device)
        rot = matrix_from_quat(quat_from_euler_xyz(*rpy.unbind()))
        assert torch.allclose(robot.data.body_inertia.torch[:, i].reshape(-1,3,3), (rot@tensor@rot.T).expand(robot.num_instances,3,3), rtol=1e-3, atol=1e-7)
        assert torch.allclose(robot.data.body_com_pose_b.torch[:, i, :3], xyz.expand(robot.num_instances,3), atol=1e-6)
    for joint in source.findall('joint'):
        if joint.get('type') == 'fixed':
            continue
        index = robot.joint_names.index(joint.get('name'))
        limits = joint.find('limit')
        expected = torch.tensor([float(limits.get('lower')), float(limits.get('upper'))], device=robot.device)
        assert torch.allclose(robot.data.joint_pos_limits.torch[:, index], expected.expand(robot.num_instances,2), atol=1e-5)
    from isaaclab.sim.utils import get_current_stage
    from pxr import Usd, UsdPhysics
    stage = get_current_stage()
    frames = {}
    for prim in Usd.PrimRange(stage.GetPrimAtPath('/World/envs/env_0/Robot')):
        if prim.IsA(UsdPhysics.Joint):
            targets = [str(v) for key in ('body0', 'body1') for v in prim.GetRelationship('physics:'+key).GetTargets()]
            assert targets and all(v.startswith('/World/envs/env_0/Robot/') for v in targets), 'Fixture or cross-robot joint'
            frames[str(prim.GetPath())] = {key: str(prim.GetAttribute('physics:'+key).Get()) for key in
                ('axis', 'localPos0', 'localPos1', 'lowerLimit', 'upperLimit')}
    for side in ('left', 'right'):
        index = robot.body_names.index(side+'_wheel')
        m, r, w = profile['wheel_mass_kg'], profile['radius_m'], profile['width_m']
        expected = torch.diag(torch.tensor([m*(3*r*r+w*w)/12, m*r*r/2, m*(3*r*r+w*w)/12], device=robot.device))
        assert torch.allclose(robot.data.body_inertia.torch[:, index].reshape(-1,3,3), expected.expand(robot.num_instances,3,3), atol=1e-6)
        assert torch.allclose(robot.data.body_mass.torch[:, index], torch.full_like(robot.data.body_mass.torch[:, index], m))
        assert torch.allclose(robot.data.body_com_pose_b.torch[:, index, :3], torch.zeros_like(robot.data.body_com_pose_b.torch[:, index, :3]), atol=1e-7)
        adapter = robot.body_names.index(side+'_wheel_adapter')
        mass, size = profile['adapter_mass_kg'], profile['adapter_size_m']
        adapter_inertia = torch.diag(torch.tensor([mass*(size[(i+1)%3]**2 + size[(i+2)%3]**2)/12 for i in range(3)], device=robot.device))
        assert torch.allclose(robot.data.body_inertia.torch[:, adapter].reshape(-1,3,3), adapter_inertia.expand(robot.num_instances,3,3), atol=1e-7)
        assert torch.allclose(robot.data.body_mass.torch[:, adapter], torch.full_like(robot.data.body_mass.torch[:, adapter], mass))
        dof = robot.joint_names.index(side+'_wheel_joint')
        limits = robot.data.joint_pos_limits.torch[:, dof]
        assert bool((limits[:, 0] < -1e6).all() & (limits[:, 1] > 1e6).all()), 'Hub not continuous'
    save('joint-frames.json', frames)
    save('native-model.json', {'profile': profile, 'is_fixed_base': robot.is_fixed_base,
        'bodies': robot.body_names, 'joints': robot.joint_names,
        'buffers': {n: getattr(robot.data, n).torch.cpu().tolist() for n in
            ('body_mass', 'body_inertia', 'body_com_pose_b', 'body_link_pose_w', 'joint_pos_limits', 'joint_effort_limits', 'joint_vel_limits')}})


if __name__ == '__main__':
    main()
