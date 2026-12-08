"""Same native Green scene/WBC for 1, 2 and 100; no factory dependencies."""
import argparse
import json
import os
from pathlib import Path
import time
import numpy as np
from .profiling import StepProfile, attach
from .evidence import batch_result, compare_neighbors, separated_envelopes


def diagnostic_device(num_envs, requested):
    """Small articulations avoid the measured GPU solver latency; explicit devices win."""
    return requested if requested is not None else ("cpu" if num_envs == 1 else "cuda:0")


def diagnostic_kit_args(num_envs, kit_args):
    """Pin the measured single-env setting; preserve explicit Kit overrides."""
    setting = '--/persistent/physics/numThreads'
    if num_envs != 1 or any(arg.partition('=')[0] == setting for arg in kit_args.split()):
        return kit_args
    return (kit_args + ' ' + setting + '=0').strip()


def save(name, value):
    Path(name).write_text(json.dumps(value, indent=2, default=str) + '\n')


class NativePhysicsAudit:
    """Prove no cross-env contacts using disjoint live collider envelopes at every substep.

    Raw Python contact event reports are unavailable on the pinned direct-step path.
    Positive support is measured separately by the unchanged native foot force sensor.
    """
    def __init__(self, env):
        import torch
        from .isolation import collision_radii
        self.env = env
        self.robot = env.scene['robot']
        radii, inventory = collision_radii(self.robot)
        save('collision-envelopes.json', inventory)
        self.radii = torch.as_tensor(radii, device=env.device)[None, :, None]
        self.counts = np.zeros(env.num_envs, dtype=np.int64)
        self.cross = []
        self.substeps = 0
        self.original_step = env.sim.step
        env.sim.step = self.step

    def step(self, *args, **kwargs):
        import warp as wp
        self.original_step(*args, **kwargs)
        self.substeps += 1
        positions = wp.to_torch(self.robot.root_view.get_link_transforms())[:, :, :3]
        lower = (positions - self.radii).amin(1)
        upper = (positions + self.radii).amax(1)
        self.lower, self.upper = lower.cpu().numpy(), upper.cpu().numpy()
        if not separated_envelopes(self.lower, self.upper):
            self.cross.append({'substep': self.substeps, 'envelope_overlap_or_invalid': True})

    def report(self):
        return {'method': 'disjoint conservative actual-collider envelopes at every native substep',
                'per_env_supported_controls': self.counts.tolist(),
                'envelope_overlap_or_invalid': self.cross, 'all_substeps_disjoint': not self.cross,
                'substeps': self.substeps,
                'raw_contact_event_reporting': 'unavailable; no zero-event inference'}

    def close(self):
        self.env.sim.step = self.original_step


def snapshot(env, policy):
    robot = env.scene['robot']
    result = {n: getattr(robot.data, n).torch.cpu().numpy().copy() for n in
              ('root_pose_w', 'root_vel_w', 'joint_pos', 'joint_vel')}
    result.update(counts=env.episode_length_buf.cpu().numpy().copy(),
                  clock=np.array(env.common_step_counter),
                  actions=env.action_manager.action.cpu().numpy().copy(),
                  previous_actions=env.action_manager.prev_action.cpu().numpy().copy())
    result['gait'] = np.array([[r.elapsed_s, r.displacement_m, *r.steps, r.alternations] for r in env.green_forward_runs])
    result['sampler_clock'] = np.array(env.green_forward_controls)
    for n in ('commands', 'actions', 'last_obs', 'last_target'):
        result['wbc_' + n] = getattr(policy.controller, n).copy()
    for n in ('direct', 'last_targets', 'limit_clips'):
        result[n] = getattr(policy, n).copy()
    return result


def reset_audit(env, policy, methods):
    import torch
    robot = env.scene['robot']
    before = snapshot(env, policy)
    try:
        for n, method in methods.items():
            setattr(robot, n, method)
        env.reset(env_ids=torch.tensor([0], device=env.device), seed=91)
        policy.reset([0])
    finally:
        guard_root(robot)
    after = snapshot(env, policy)
    result = compare_neighbors(before, after, 0)
    result.update(reset_env=0, before={k: v.tolist() for k, v in before.items()},
                  after={k: v.tolist() for k, v in after.items()})
    save('selected-reset.json', result)
    if not result['pass']:
        raise RuntimeError('Selected reset changed a neighbor or global clock')
    return result


def guard_root(robot):
    def forbidden(*args, **kwargs):
        raise RuntimeError('Root write outside initial/selected episode reset')
    methods = {n: getattr(robot, n) for n in dir(robot) if n.startswith('write_root_')}
    for n in methods:
        setattr(robot, n, forbidden)
    return methods


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--num_envs', type=int, choices=(1, 2, 100), default=2)
    parser.add_argument('--controls', type=int, default=1400)
    parser.add_argument('--profile', action='store_true', help='Attribute host time after 100 warmup controls')
    parser.add_argument('--native_video', action='store_true')
    add_launcher_args(parser)
    parser.set_defaults(device=None)
    args = parser.parse_args()
    args.device = diagnostic_device(args.num_envs, args.device)
    args.kit_args = diagnostic_kit_args(args.num_envs, args.kit_args)
    if not 1 <= args.controls <= 5000:
        raise ValueError('Bounded diagnostic requires 1..5000 controls')
    Path('native.pid').write_text(str(os.getpid()))
    from green_locomotion.wbc_task import GreenWBCCfg, make_env
    from green_locomotion.wbc_policy import NativeGreenWBC
    import torch
    cfg = GreenWBCCfg()
    cfg.scene.num_envs = args.num_envs
    cfg.episode_length_s = args.controls * .02 + 2
    cfg.seed = 17
    if args.native_video:
        from green_presentation.profile import apply_profile, load_profile
        args.enable_cameras = True
        apply_profile(cfg, load_profile(Path(os.environ['GREEN_DIAGNOSTIC_PROFILE'])),
                      Path('video').resolve(), include_background=False)
        cfg.video_recorders[0].video_length = 250
    report = {'scope': 'Green walking diagnostic only; no factory/pickup acceptance',
              'execution_error': None, 'walking_acceptance': False}
    with launch_simulation(cfg, args):
        env = make_env(cfg)
        import carb.settings
        report['numThreads'] = carb.settings.get_settings().get('/persistent/physics/numThreads')
        audit = NativePhysicsAudit(env)
        profile = StepProfile()
        try:
            for i in range(env.num_envs):
                env.reset(env_ids=torch.tensor([i], device=env.device), seed=(17, 43, 91)[i % 3])
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
            report['provenance'] = policy.provenance
            save('effective-config.json', cfg.to_dict())
            robot = env.scene['robot']
            save('native-model.json', {
                'body_names': robot.body_names, 'joint_names': robot.joint_names,
                'is_fixed_base': robot.is_fixed_base,
                'buffers': {n: getattr(robot.data, n).torch.cpu().tolist() for n in
                            ('body_mass', 'body_inertia', 'joint_armature', 'joint_pos_limits',
                             'joint_effort_limits', 'joint_vel_limits')},
                'seeds': [(17, 43, 91)[i % 3] for i in range(env.num_envs)],
                'spacing_m': cfg.scene.env_spacing, 'dt': cfg.sim.dt, 'decimation': cfg.decimation})
            methods = guard_root(robot)
            sensor = env.scene.sensors['contact_forces']
            feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
            if args.profile:
                attach(profile, env, policy, audit)
            measured_start = None
            started = time.monotonic()
            target_active = np.zeros(env.num_envs, dtype=np.int64)
            with Path('trace.jsonl').open('w') as trace, torch.inference_mode():
                for step in range(args.controls):
                    if step == 100:
                        if env.device.startswith("cuda"):
                            torch.cuda.synchronize(env.device)
                        measured_start = time.monotonic()
                        if args.profile:
                            profile.start()
                    # Two seconds stabilization uses active WBC, never zero joint actions.
                    policy.command({'lin_vel_x': .5 if step >= 100 else 0.})
                    action = policy.action(env)
                    target_active += np.any(np.abs(policy.controller.actions) > 1e-8, axis=1)
                    _, _, terminated, truncated, _ = env.step(action)
                    rows = [r.report() for r in env.green_forward_runs]
                    forces = sensor.data.net_normal_forces_w_history.torch[:, :, feet].norm(dim=-1).amax(1)
                    audit.counts += (forces.amax(1) > 5.).cpu().numpy()
                    with profile.section('trace'):
                        trace.write(json.dumps({'control': step + 1, 'clock': env.common_step_counter,
                            'episode_counts': env.episode_length_buf.cpu().tolist(),
                            'root_pose': robot.data.root_pose_w.torch.cpu().tolist(),
                            'root_velocity': robot.data.root_vel_w.torch.cpu().tolist(),
                            'feet_normal_N': forces.cpu().tolist(),
                            'outcomes': [{k: v for k, v in row.items() if k != 'step_events'} for row in rows],
                            'targets': action.cpu().tolist(), 'wbc_actions': policy.controller.actions.tolist(),
                            'supported_controls': audit.counts.tolist(),
                            'separation_substeps': audit.substeps, 'envelope_lower': audit.lower.tolist(),
                            'envelope_upper': audit.upper.tolist(), 'all_substeps_disjoint': not audit.cross}) + '\n')
                    if bool((terminated | truncated).any()):
                        raise RuntimeError('Unexpected automatic reset')
                    if not env.green_forward_state_finite or audit.cross:
                        raise RuntimeError('Nonfinite state or cross-environment contact')
                    if step % 100 == 0:
                        print('DIAGNOSTIC_PROGRESS', step + 1, 'dx_range',
                              min(r['displacement_m'] for r in rows), max(r['displacement_m'] for r in rows), flush=True)
                    if any(r['fallen'] for r in rows):
                        report['stopped_reason'] = 'observed_fall'
                        break
                    if all(r['walking_success'] for r in rows):
                        break
            if env.device.startswith("cuda"):
                torch.cuda.synchronize(env.device)
            measured_end = time.monotonic()
            save("step-profile.json", profile.finish(step + 1 - 100, env.step_dt))
            if measured_start is not None:
                wall = measured_end - measured_start
                report["steady_state"] = {"controls": step + 1 - 100, "wall_seconds": wall,
                    "simulation_seconds": (step + 1 - 100) * env.step_dt,
                    "real_time_factor": (step + 1 - 100) * env.step_dt / wall}
            elapsed = measured_end - started
            report.update(batch_result(rows, env.num_envs))
            report['final_root_pose'] = robot.data.root_pose_w.torch.cpu().tolist()
            report.update(controls=step + 1, simulation_seconds=(step + 1) * env.step_dt,
                          wall_seconds=elapsed, env_controls_per_second=(step + 1) * env.num_envs / elapsed,
                          active_wbc_controls=target_active.tolist(), root_write_guards=list(methods),
                          peak_torch_vram_bytes=(torch.cuda.max_memory_allocated(env.device)
                              if env.device.startswith("cuda") else 0))
            # Audit after outcomes are frozen: a reset is never part of reaching ten metres.
            report['contact_coverage_pass'] = bool((audit.counts > 0).all()) and not audit.cross
            report['selected_reset_pass'] = reset_audit(env, policy, methods)['pass']
            report['walking_acceptance'] = report['all_walked_10m'] and report['contact_coverage_pass'] and bool((target_active > 0).all())
            if not report['contact_coverage_pass']:
                raise RuntimeError('Missing native support or collision separation evidence')
        except Exception as error:
            report['execution_error'] = repr(error)
            raise
        finally:
            report['physics_audit'] = audit.report()
            save('result.json', report)
            profile.close()
            audit.close()
            env.close()


if __name__ == '__main__':
    main()
