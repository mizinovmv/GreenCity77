"""Bounded actual Green WBC physics: native contacts, read-only root after reset."""
import argparse
import json
import os
from pathlib import Path
import numpy as np
from .handoff import load_handoff


def support_gate(foot_forces, episode_ages):
    """Only a newly reset row gets the initial15-control contact grace."""
    return all(age <= 15 or max(forces) > 5. for forces, age in zip(foot_forces, episode_ages, strict=True))


def handoff_metrics(initial_q, observed_q, target_q):
    """A gait-phase arm can approach the new target from either direction."""
    initial_q, observed_q, target_q = [np.asarray(v, np.float32) for v in (initial_q, observed_q, target_q)]
    delta, error = observed_q - initial_q, observed_q - target_q
    valid = all(v.shape == (2,) and np.isfinite(v).all() for v in (initial_q, observed_q, target_q))
    return {'shoulder_wrist_delta_rad': delta.tolist(), 'shoulder_wrist_tracking_error_rad': error.tolist(),
            'pass': bool(valid and np.all(np.abs(delta) > .01) and np.all(np.abs(error) < .05))}


def main(configure_visuals=None):
    handoff = load_handoff()
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--num_envs', type=int, default=2)
    parser.add_argument('--zero_seconds', type=float, default=2.)
    parser.add_argument('--motion_seconds', type=float, default=3.)
    parser.add_argument('--proof_seeds', type=int, nargs='+', default=[17, 43, 91])
    parser.add_argument('--ten_metre_proof', action='store_true')
    parser.add_argument('--native_video', action='store_true')
    parser.add_argument('--velocity', type=float, default=.2)
    add_launcher_args(parser)
    args = parser.parse_args()
    if len(args.proof_seeds) not in (1, 2, 3) or len(set(args.proof_seeds)) != len(args.proof_seeds):
        raise ValueError('Request1–3 distinct proof seeds')
    motion_limit = 98. if args.ten_metre_proof else 5.
    if args.num_envs not in (1, 2) or (args.ten_metre_proof and args.num_envs != 2) or not 0 < args.zero_seconds <= 5 or not 0 <= args.motion_seconds <= motion_limit or not 0 <= args.velocity <= .5 or (args.zero_seconds + args.motion_seconds) / .02 > 5000:
        raise ValueError('Scoped WBC diagnostic requires1–2env, <=5s zero, <=5000controls, <=.5m/s')
    Path('native.pid').write_text(str(os.getpid()) + '\n')
    from .wbc_task import GreenWBCCfg, make_env
    from .wbc_policy import NativeGreenWBC
    from green_arena.inputs import load_inputs
    import torch
    cfg = GreenWBCCfg()
    cfg.scene.num_envs = args.num_envs
    cfg.episode_length_s = args.zero_seconds + args.motion_seconds + 2.
    if args.native_video:
        args.enable_cameras = True  # Kit selects installed headless.rendering experience/Replicator.
        from isaaclab_visualizers.kit import KitVisualizerCfg
        from isaaclab.envs.utils.video_recorder_cfg import VideoRecorderCfg
        cfg.sim.visualizer_cfgs = [KitVisualizerCfg(headless=True, eye=(2.5, -3.5, 1.), lookat=(0., 0., 0.),
            origin_type='asset', origin_env_index=0, origin_track_path='robot', window_width=640, window_height=480)]
        cfg.video_recorders = [VideoRecorderCfg(source='visualizer:kit', output_dir=str(Path('video').resolve()),
            video_length=5000, frame_stride=2, output_filename_prefix='green-native-wbc')]

    if configure_visuals is not None:
        configure_visuals(cfg)
    initial_seeds = (args.proof_seeds[:2] + [43])[:args.num_envs] if args.ten_metre_proof else [17, 43][:args.num_envs]
    report = {'full_model': [106, 53, 41], 'dt': .001, 'decimation': 20,
              'physics_handoff': handoff, 'walking_acceptance': False, 'zero_nav_accepted': False,
              'execution_error': None, 'seeds': args.proof_seeds if args.ten_metre_proof else initial_seeds,
              'ten_metre_proof': args.ten_metre_proof, 'native_video': args.native_video, 'completed_seed_proofs': []}
    with launch_simulation(cfg, args):
        env = make_env(cfg)
        error = None
        try:
            robot = env.scene['robot']
            for index, seed in enumerate(initial_seeds):
                env.reset(env_ids=torch.tensor([index], device=env.device), seed=seed)
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
            report['provenance'] = policy.provenance
            report['joint_names'], report['leader_names'] = robot.joint_names, policy.leaders
            report['policy_to_native_names'] = dict(zip(policy.controller.joint_names, policy.native_names))
            report['drive_profile'] = {n: {k: getattr(d, k) for k in ('stiffness', 'damping', 'armature', 'joint_effort_limit', 'joint_velocity_limit')}
                                       for n, d in cfg.scene.robot.actuators.items()}
            report['native_joint_buffers'] = {name: getattr(robot.data, name).torch.cpu().tolist() for name in
                ('joint_stiffness', 'joint_damping', 'joint_armature', 'joint_effort_limits', 'joint_vel_limits', 'joint_pos_limits')}
            # Verify explicit actuator numerical gains separately from passive native PD buffers.
            from .wbc_dynamics import parameters
            from .old_wbc import NATIVE_JOINT_MAP
            config = policy.controller.cfg
            for group, actuator in robot.actuators.items():
                for local_index, name in enumerate(actuator.joint_names):
                    native_index = robot.joint_names.index(name)
                    if name in policy.leaders:
                        profile = parameters(next((p for p, n in NATIVE_JOINT_MAP.items() if n == name), name), config)
                        for field in ('stiffness', 'damping'):
                            actual = getattr(actuator, field)[:, local_index]
                            assert torch.allclose(actual, torch.full_like(actual, profile[field]))
                        rotor = profile['armature']
                    else:
                        rotor = .005
                    actual = robot.data.joint_armature.torch[:, native_index]
                    assert torch.allclose(actual, torch.full_like(actual, rotor))
            report['native_rotor_and_explicit_gains_verified'] = True
            source = load_inputs()
            mimics = [(robot.joint_names.index(j.get('name')), robot.joint_names.index(j.find('mimic').get('joint')),
                       float(j.find('mimic').get('multiplier', 1)), float(j.find('mimic').get('offset', 0)))
                      for j in source.findall('joint') if j.find('mimic') is not None]
            assert len(mimics) == 12
            from isaaclab.sim.utils import get_current_stage
            # Cooked articulation joint frames, axes and body relations, not merely URDF metadata.
            frames = {}
            for prim in get_current_stage().Traverse():
                if str(prim.GetPath()).startswith('/World/envs/env_0/Robot/Physics/'):
                    frames[str(prim.GetPath())] = {key: str(prim.GetAttribute('physics:' + key).Get()) for key in
                        ('axis', 'localPos0', 'localRot0', 'localPos1', 'localRot1', 'lowerLimit', 'upperLimit')}
                    frames[str(prim.GetPath())]['bodies'] = [str(prim.GetRelationship('physics:' + key).GetTargets()) for key in ('body0', 'body1')]
            report['cooked_joint_frames'] = frames
            def forbidden(*args, **kwargs):
                raise RuntimeError('Root write attempted after WBC initialization')
            guarded = []
            root_methods = {}
            for name in dir(robot):
                if name.startswith('write_root_'):
                    root_methods[name] = getattr(robot, name)
                    setattr(robot, name, forbidden)
                    guarded.append(name)
            report['root_write_guards'] = guarded
            sensor = env.scene.sensors['contact_forces']
            feet, _ = robot.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
            sensor_feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
            initial = robot.data.root_pos_w.torch.clone()
            zero_controls = round(args.zero_seconds / env.step_dt)
            total = zero_controls + round(args.motion_seconds / env.step_dt)
            peak_mimic = 0.
            live_seeds = initial_seeds.copy()
            participating = [i < len(args.proof_seeds) for i in range(env.num_envs)] if args.ten_metre_proof else [True] * env.num_envs
            age = np.zeros(env.num_envs, np.int64)
            reached = [None] * env.num_envs
            handoff_done = [False] * env.num_envs
            handoff_q = [None] * env.num_envs
            selected_reset_done = False
            shoulder = robot.joint_names.index('left_shoulder_pitch_joint')
            wrist = robot.joint_names.index('left_wrist_pitch_joint')
            hand_ids = [shoulder, wrist]
            completed = report['completed_seed_proofs']

            with Path('wbc-trace.jsonl').open('w') as trace, torch.inference_mode():
                for step in range(total):
                    moving = step >= zero_controls
                    for index in range(env.num_envs):
                        nav = args.velocity if participating[index] and age[index] >= zero_controls else 0.
                        ramp = 0.
                        if reached[index] is not None:
                            nav = 0.
                            ramp = min(1., (step - reached[index]) * env.step_dt)
                        policy.command({'lin_vel_x': nav, 'left_shoulder_pitch_joint': .1 * ramp,
                                        'left_wrist_pitch_joint': .08 * ramp}, env_ids=[index])

                    targets = policy.action(env)
                    _, reward, terminated, truncated, _ = env.step(targets)
                    q = robot.data.joint_pos.torch
                    mimic = max(float((q[:, follower] - a * q[:, leader] - b).abs().max()) for follower, leader, a, b in mimics)
                    peak_mimic = max(peak_mimic, mimic)
                    forces = sensor.data.net_normal_forces_w_history.torch[:, :, sensor_feet].norm(dim=-1).amax(1)
                    finite = env.green_forward_state_finite and bool(torch.isfinite(reward).all())
                    episodes = [r.report() for r in env.green_forward_runs]
                    age += 1
                    row = {'control': step + 1, 'time_s': (step + 1) * env.step_dt, 'stage': 'motion' if moving else 'zero', 'live_seeds': live_seeds.copy(),
                           'phase': ['handoff' if r is not None else ('zero' if a <= zero_controls else 'walk') for r, a in zip(reached, age)],
                           'root_pose': robot.data.root_pose_w.torch.cpu().tolist(),
                           'root_velocity': robot.data.root_vel_w.torch.cpu().tolist(),
                           'feet_pose': robot.data.body_link_pose_w.torch[:, feet].cpu().tolist(),
                           'feet_normal_N': forces.cpu().tolist(), 'q': q.cpu().tolist(),
                           'dq': robot.data.joint_vel.torch.cpu().tolist(), 'targets': targets.cpu().tolist(),
                           'wbc_obs': policy.controller.last_obs.tolist(), 'wbc_action': policy.controller.actions.tolist(),
                           'applied_torque': robot.data.applied_torque.torch.cpu().tolist(),
                           'mimic_error': mimic, 'episodes': episodes, 'finite': finite}
                    trace.write(json.dumps(row) + '\n')
                    trace.flush()
                    gates = {'finite': finite, 'no_reset': not bool((terminated | truncated).any()),
                             'upright': all(not r['fallen'] and r['min_height_m'] >= .8 and r['max_tilt_rad'] <= .35 for r in episodes),
                             'support': support_gate(forces.cpu().tolist(), age), 'mimic': mimic < .05,
                             'zero_drift': bool((((robot.data.root_pos_w.torch - initial)[:, :2].norm(dim=1) <= .15)
                                                | torch.as_tensor(age > zero_controls, device=env.device)).all())}
                    report.update(controls=step + 1, gates=gates, results=episodes, peak_mimic_rad=peak_mimic)
                    if not all(gates.values()):
                        report['stopped_reason'] = next(n for n, passed in gates.items() if not passed)
                        break
                    if step + 1 == zero_controls:
                        report['zero_nav_accepted'] = True
                        print('GREEN_WBC_ZERO_PASS', json.dumps(episodes), flush=True)
                    if args.ten_metre_proof:
                        for index, episode in enumerate(episodes):
                            if participating[index] and reached[index] is None and episode['walking_success']:
                                reached[index] = step
                                handoff_q[index] = q[index, hand_ids].cpu().numpy().copy()
                                print('GREEN_WBC_10M', live_seeds[index], json.dumps(episode), flush=True)
                            if reached[index] is not None and not handoff_done[index] and step - reached[index] >= 75:
                                observed = q[index, hand_ids].cpu().numpy()
                                hand_targets = policy.last_targets[index, [policy.leaders.index(n) for n in
                                                                           ('left_shoulder_pitch_joint', 'left_wrist_pitch_joint')]]
                                handoff = handoff_metrics(handoff_q[index], observed, hand_targets)
                                handoff.update(duration_s=(step - reached[index]) * env.step_dt,
                                               no_episode_reset=True, body_ref_rad=.1, direct_wrist_ref_rad=.08)
                                if not handoff['pass']:
                                    report['failed_handoff'] = {'seed': live_seeds[index], **handoff}
                                    raise RuntimeError('Named body/wrist handoff failed motion/target tracking checks')
                                completed.append({'seed': live_seeds[index], 'env': index, 'episode': episode, 'handoff': handoff, 'limit_clip_controls': int(policy.limit_clips[index])})
                                handoff_done[index] = True
                        if all(done or not active for done, active in zip(handoff_done, participating)) and not selected_reset_done:
                            reset_seed = args.proof_seeds[2] if len(args.proof_seeds) == 3 else 17
                            # This is the INITIAL reset of a NEW episode in env0, never a mid-episode root write.
                            survivor = {n: getattr(robot.data, n).torch[1].clone() for n in
                                        ('root_pose_w', 'root_vel_w', 'joint_pos', 'joint_vel')}
                            controller_survivor = {n: getattr(policy.controller, n)[1].copy() for n in
                                                   ('commands', 'actions', 'last_obs', 'last_target')}
                            direct_survivor = policy.direct[1].copy()
                            try:
                                for name, method in root_methods.items():
                                    setattr(robot, name, method)
                                env.reset(env_ids=torch.tensor([0], device=env.device), seed=reset_seed)
                                policy.reset([0])
                            finally:
                                for name in root_methods:
                                    setattr(robot, name, forbidden)
                            differences = {n: float((getattr(robot.data, n).torch[1] - value).abs().max()) for n, value in survivor.items()}
                            state_isolated = all(np.array_equal(getattr(policy.controller, n)[1], value) for n, value in controller_survivor.items())
                            state_isolated = state_isolated and np.array_equal(policy.direct[1], direct_survivor)
                            report['native_selected_reset'] = {'reset_env': 0, 'new_seed': reset_seed, 'survivor_env': 1,
                                'survivor_max_errors': differences, 'controller_exactly_unchanged': state_isolated}
                            if not state_isolated or max(differences.values()) > 2e-6:
                                raise RuntimeError('Native selected reset affected survivor environment')
                            initial[0] = robot.data.root_pos_w.torch[0]
                            if len(args.proof_seeds) == 3:
                                live_seeds[0], age[0], reached[0], handoff_done[0] = reset_seed, 0, None, False
                            selected_reset_done = True
                        if len(completed) == len(args.proof_seeds):
                            report['walking_acceptance'] = True
                            break
                    if step % 50 == 0:
                        brief = [{k: r[k] for k in ('elapsed_s', 'displacement_m', 'steps', 'alternations', 'min_height_m', 'max_tilt_rad')} for r in episodes]
                        print('GREEN_WBC_PROGRESS', step, json.dumps(brief), flush=True)

            report['walking_acceptance'] = (args.ten_metre_proof and report['zero_nav_accepted']
                and len(completed) == len(args.proof_seeds) and all(p['episode']['walking_success'] and p['handoff']['pass'] for p in completed))
            report['position_limit_clip_controls'] = policy.limit_clips.tolist()
            # Same-path survivor check plus selected reset of all owned controller buffers.
            before = {n: getattr(policy.controller, n).copy() for n in ('commands', 'actions', 'last_obs', 'last_target')}
            policy.reset([0])
            report['selected_controller_reset_isolation'] = all(np.array_equal(getattr(policy.controller, n)[1:], v[1:]) for n, v in before.items())
            assert report['selected_controller_reset_isolation']
        except Exception as exception:
            error = exception
            report['execution_error'] = repr(exception)
        finally:
            Path('wbc-result.json').write_text(json.dumps(report, indent=2) + '\n')
            print('GREEN_WBC_RESULT', json.dumps({k: report.get(k) for k in
                ('controls', 'zero_nav_accepted', 'walking_acceptance', 'stopped_reason', 'execution_error', 'results')}), flush=True)
            env.close()
        if error is not None:
            raise error


if __name__ == '__main__':
    main()
