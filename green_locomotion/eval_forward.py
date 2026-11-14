"""Fixed-seed first-episode diagnostic, with root writes forbidden after reset."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from .handoff import load_handoff
from .resume_standing import owned_checkpoint


def main():
    handoff = load_handoff()
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--resume_manifest', required=True)
    parser.add_argument('--seconds', type=float, default=5.)
    parser.add_argument('--step_reference', action='store_true')
    parser.add_argument('--slow_transfer', action='store_true')
    parser.add_argument('--reference_stride', type=float, default=.08)
    parser.add_argument('--output', default='evaluation.json')
    add_launcher_args(parser)
    args = parser.parse_args()
    if not 0 < args.seconds <= 90:
        raise ValueError('Evaluation must be bounded to 0..90 seconds')
    if not 0 <= args.reference_stride <= .08:
        raise ValueError('Reference stride must be bounded to 0...08rad')
    checkpoint = owned_checkpoint(args.resume_manifest)
    from .forward_task import GreenForwardCfg, GreenForwardPPOCfg, make_env, sample_forward, write_diagnostic
    from isaaclab_rl.rsl_rl import RslRlVecEnvWrapper, create_rsl_rl_runner, handle_deprecated_rsl_rl_cfg, check_rsl_rl_version
    import torch
    cfg = GreenForwardCfg()
    seeds = [17, 43, 91]
    cfg.scene.num_envs = len(seeds)
    cfg.episode_length_s = args.seconds + 1.

    def observe(env):
        return torch.zeros_like(sample_forward(env))

    cfg.terminations.fall.func = observe
    agent = handle_deprecated_rsl_rl_cfg(GreenForwardPPOCfg(), check_rsl_rl_version())
    with launch_simulation(cfg, args):
        env = RslRlVecEnvWrapper(make_env(cfg), clip_actions=agent.clip_actions)
        try:
            runner = create_rsl_rl_runner(env, agent)
            runner.load(str(checkpoint))
            policy = runner.get_inference_policy(device=env.device)
            base = env.unwrapped
            if args.step_reference:
                from .step_reference import attach
                attach(base, stride=args.reference_stride, slow_transfer=args.slow_transfer)
            robot = base.scene['robot']
            for index, seed in enumerate(seeds):
                base.reset(env_ids=torch.tensor([index], device=env.device), seed=seed)
            obs = env.get_observations()

            def forbidden(*args, **kwargs):
                raise RuntimeError('Root write attempted during forward evaluation')

            for name in ('write_root_pose_to_sim_index', 'write_root_velocity_to_sim_index',
                         'write_root_pose_to_sim_mask', 'write_root_velocity_to_sim_mask'):
                setattr(robot, name, forbidden)
            feet, _ = robot.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
            sensor = base.scene.sensors['contact_forces']
            sensor_feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
            rows = []
            execution_error = None
            try:
                with torch.inference_mode():
                    for step in range(math.ceil(args.seconds / base.step_dt)):
                        obs, _, _, _ = env.step(policy(obs))
                        if step % 16 == 0:
                            rows.append({'control': step + 1,
                                         'root_pose': robot.data.root_pose_w.torch.cpu().tolist(),
                                         'feet_pose': robot.data.body_link_pose_w.torch[:, feet].cpu().tolist(),
                                         'foot_force_N': sensor.data.net_normal_forces_w_history.torch[:, :, sensor_feet].norm(dim=-1).amax(1).cpu().tolist(),
                                         'joint_pos': robot.data.joint_pos.torch.cpu().tolist(),
                                         'joint_target': robot.data.joint_pos_target.torch.cpu().tolist(),
                                         'episodes': [r.report() for r in base.green_forward_runs]})
                        if all(r.fallen or not r.finite for r in base.green_forward_runs):
                            break
            except Exception as error:
                execution_error = error
            write_diagnostic(base)
            results = [{'seed': seed, **run.report()} for seed, run in zip(seeds, getattr(base, 'green_forward_runs', []))]
            report = {'checkpoint': str(checkpoint),
                      'checkpoint_sha256': hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
                      'step_reference': args.step_reference, 'slow_transfer': args.slow_transfer, 'reference_stride_rad': args.reference_stride, 'physics_handoff': handoff, 'root_writes_guarded': True, 'results': results,
                      'execution_error': None if execution_error is None else str(execution_error),
                      'rows': rows, 'walking_acceptance': execution_error is None and len(results) == len(seeds) and all(r['walking_success'] for r in results)}
            Path(args.output).write_text(json.dumps(report, indent=2))
            print('GREEN_FORWARD_RESULT', json.dumps(results), flush=True)
            if execution_error is not None:
                raise execution_error
        finally:
            env.close()


if __name__ == '__main__':
    main()
