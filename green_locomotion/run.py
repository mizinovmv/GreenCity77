"""Train fresh via native Lab entrypoint, or evaluate first episodes on three seeds."""
import argparse
import hashlib
import json
import sys
from dataclasses import asdict
from pathlib import Path
from .handoff import load_handoff
from .evidence import Episode


def main():
    handoff = load_handoff()
    mode = sys.argv.pop(1)
    if mode == 'train':
        if any(x.startswith('--checkpoint') for x in sys.argv):
            raise ValueError('Initial training must start from random weights')
        from isaaclab_rl.entrypoints import run_train_cli
        sys.argv += ['--external_callback', 'green_locomotion.task.register', '--task', 'Green-Walk-10m-v0']
        run_train_cli()
        return
    if mode != 'eval':
        raise ValueError('Expected train or eval')
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--checkpoint', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--seeds', nargs='+', type=int, default=[17, 43, 91])
    add_launcher_args(parser)
    args = parser.parse_args()
    from .task import GreenWalkCfg, GreenPPOCfg, make_env
    import torch
    from isaaclab_rl.rsl_rl import RslRlVecEnvWrapper, create_rsl_rl_runner, handle_deprecated_rsl_rl_cfg, check_rsl_rl_version
    cfg, agent = GreenWalkCfg(), GreenPPOCfg()
    agent = handle_deprecated_rsl_rl_cfg(agent, check_rsl_rl_version())
    cfg.scene.num_envs = 1
    cfg.observations.policy.enable_corruption = False
    cfg.commands.base_velocity.ranges.lin_vel_x = (.5, .5)
    results = []
    with launch_simulation(cfg, args):
        env = RslRlVecEnvWrapper(make_env(cfg=cfg), clip_actions=agent.clip_actions)
        try:
            runner = create_rsl_rl_runner(env, agent)
            runner.load(args.checkpoint)
            policy = runner.get_inference_policy(device=env.device)
            for seed in args.seeds:
                env.seed(seed)
                obs, _ = env.reset()
                run = Episode(tuple(env.unwrapped.scene['robot'].data.root_pos_w.torch[0].cpu().tolist()))
                with torch.inference_mode():
                    for step in range(env.max_episode_length):
                        obs, _, done, _ = env.step(policy(obs))
                        position, contact, fallen = env.unwrapped.green_sample
                        run.step(position[0].cpu().tolist(), contact[0].cpu().tolist(),
                                 bool(fallen[0]), (step + 1) * env.unwrapped.step_dt)
                        if run.outcome != 'running' or bool(done[0]):
                            break
                if run.outcome == 'running':
                    run.outcome = 'timeout'
                results.append({'seed': seed, **asdict(run)})
                print('GREEN_ROLLOUT', json.dumps(results[-1]), flush=True)
        finally:
            env.close()
    report = {'checkpoint': str(Path(args.checkpoint).resolve()),
              'checkpoint_sha256': hashlib.sha256(Path(args.checkpoint).read_bytes()).hexdigest(),
              'physics_handoff': handoff, 'results': results}
    Path(args.output).write_text(json.dumps(report, indent=2))
    if len(set(args.seeds)) < 3 or not all(x['success'] for x in results):
        raise RuntimeError('Multi-seed 10m acceptance failed; evidence retained')

if __name__ == '__main__':
    main()
