"""Bounded native wheel learning with installed PPO, audits and external checkpoints."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import random
import time

def velocity_initialization(args):
    """Admit only the declared fresh velocity baseline; resumes use strict load guards."""
    if args.wheel_control != 'velocity-v1' or args.checkpoint or args.mode != 'train':
        return None
    if (args.actor_transfer or not args.safe_terminal or args.balance_objective != 'legacy'
            or args.entropy_coef != 0. or args.stage != 'stand'):
        raise ValueError('Fresh velocity lineage requires legacy-v2 entropy0 safe-terminal stand')
    return dict(interface='velocity-v1', seed=args.seed,
                initialization='fresh actor/critic/Adam; no torque transfer',
                parent_checkpoint_sha256=None, initial_gaussian_std=.3,
                wheel_reference_std_rad_s=6., initial_servo_effort_std_nm=3.888)


def duration_regression(baseline_durations, recent_durations):
    """Historical v1 resource predicate, NOT evidence of learning regression."""
    import statistics
    return bool(recent_durations and statistics.median(recent_durations)
                < .5*statistics.median(baseline_durations))


def validate_evaluation_protocol(args):
    """Expanded velocity learning has no stochastic-vs-mean legacy fallback."""
    if (args.mode == 'train' and args.wheel_control == 'velocity-v1' and
            args.iterations >= 32 and not args.matched_evaluation):
        raise ValueError('Expanded velocity learning requires cadenced matched evaluation')
    if args.matched_evaluation and (not args.checkpoint or not args.safe_terminal or
            args.wheel_control != 'velocity-v1' or args.balance_objective != 'legacy' or
            args.entropy_coef != 0. or args.stage != 'stand' or args.actor_transfer or
            args.mode not in ('train', 'characterize')):
        raise ValueError('Matched v2 requires compatible velocity checkpoint, unchanged safe legacy stand')


def validate_collector(args):
    """Large collection is opt-in compatible training; frozen evaluation stays fixed."""
    if args.num_envs not in (1, 2, 8, 32, 64, 128, 256):
        raise ValueError('Unsupported collector population')
    if args.num_envs > 64:
        validate_evaluation_protocol(args)
        if (args.mode != 'train' or not args.matched_evaluation or not args.checkpoint or
                not args.safe_terminal or args.wheel_control != 'velocity-v1'):
            raise ValueError('Large collector requires matched compatible velocity training')


def measure_balance(wrapped, runner, seed, phase, stochastic=False, fixed_horizon=False):
    """First episode of every pilot environment on the same training seed, no selection."""
    import torch
    env = wrapped.unwrapped
    env.green_phase = phase
    env.seed(seed)
    obs, _ = wrapped.reset()
    policy = runner.get_inference_policy(device=env.device)
    active = torch.ones(env.num_envs, dtype=torch.bool, device=env.device)
    rows = [None]*env.num_envs
    with torch.inference_mode():
        for step in range(env.max_episode_length):
            obs, _, done, _ = wrapped.step(policy(obs, stochastic_output=stochastic))
            for i in range(env.num_envs):
                if bool(active[i] & done[i].bool()):
                    rows[i] = {'env': i, 'duration_s': (step+1)*env.step_dt,
                               'fall': bool(env.green_last_fall[i]),
                               'native_failure': bool(env.green_last_native_failure[i])}
                    active[i] = False
            if not fixed_horizon and not bool(active.any()):
                break
    assert all(row is not None for row in rows), 'Missing first-episode result'
    env.green_phase = 'train'
    return {'seed': seed, 'scope': 'training-seed first episodes, not heldout acceptance', 'episodes': rows}


def main():
    from isaaclab.app import AppLauncher
    parser = argparse.ArgumentParser()
    AppLauncher.add_app_launcher_args(parser)
    parser.add_argument('--num_envs', type=int, choices=(1, 2, 8, 32, 64, 128, 256), default=2)
    parser.add_argument('--seed', type=int, default=20261116)
    parser.add_argument('--iterations', type=int, default=64)
    parser.add_argument('--training_deadline_epoch', type=float, default=None)
    parser.add_argument('--mode', choices=('debug', 'train', 'characterize', 'compare', 'authority', 'supported-hip', 'supported-hip-counterfactual'), default='debug')
    parser.add_argument('--mechanics', action='store_true')
    parser.add_argument('--balance_objective', choices=('legacy', 'lateral-v1'), default='legacy')
    parser.add_argument('--actor_transfer', action='store_true')
    parser.add_argument('--support_critic', action='store_true')
    parser.add_argument('--migrate_support_critic', action='store_true')
    parser.add_argument('--support_probe', action='store_true')
    parser.add_argument('--diagnostic_stand_seconds', type=float, choices=(5., 20.))
    parser.add_argument('--wheel_control', choices=('torque', 'velocity-v1'), default='torque')
    parser.add_argument('--stage', choices=('stand', 'translate', 'turn'), default='stand')
    parser.add_argument('--checkpoint')
    parser.add_argument('--matched_evaluation', action='store_true',
                        help='v2: disposable frozen evaluation or externally evaluated resume chunks')
    parser.add_argument('--comparison_checkpoint')
    parser.add_argument('--entropy_coef', type=float, choices=(0., .005), default=.005)
    parser.add_argument('--safe_terminal', action='store_true')
    parser.add_argument('--trace_stride', type=int, default=1)
    parser.add_argument('--native_video', action='store_true')
    args = parser.parse_args()
    if args.wheel_control != 'torque' and (args.mode not in ('train', 'characterize') or args.actor_transfer):
        raise ValueError('Speed-reference policy requires its own train/characterize contract; no torque actor transfer')
    if not 1 <= args.trace_stride <= 128:
        raise ValueError('Bounded trace stride 1..128 required')
    if args.num_envs > 8 and not args.safe_terminal:
        raise ValueError('Expanded training requires counted native failure terminals')
    if not 1 <= args.iterations <= 256:
        raise ValueError('Bounded 1..256 updates required')
    if args.mode in ('supported-hip', 'supported-hip-counterfactual') and (args.num_envs != 8 or args.seed != 20261116 or not args.safe_terminal or
            not args.checkpoint or args.balance_objective != 'legacy' or args.entropy_coef != 0. or args.actor_transfer or args.stage != 'stand'):
        raise ValueError('Supported hip requires fixed 8env/seed, v22 checkpoint, legacy stand and safe terminals')
    if args.mode == 'characterize' and not args.checkpoint:
        raise ValueError('Characterization requires a frozen trained checkpoint')
    if args.mode == 'authority' and (args.num_envs != 2 or not args.safe_terminal or args.checkpoint):
        raise ValueError('Authority bench requires 2env, safe terminals, no policy checkpoint')
    if args.actor_transfer and (args.mode not in ('train', 'characterize') or not args.checkpoint or not args.safe_terminal or
                               args.balance_objective != 'lateral-v1' or args.entropy_coef != 0.):
        raise ValueError('Actor transfer requires v3 balance training from retained entropy0 actor')
    if args.balance_objective != 'legacy' and not args.safe_terminal:
        raise ValueError('Reward v3 requires unchanged safe-terminal failure contract')
    if args.mode == 'compare' and (not args.checkpoint or not args.comparison_checkpoint or args.num_envs != 8 or not args.safe_terminal or args.stage != 'stand'):
        raise ValueError('Matched diagnostic requires two checkpoints, 8env, stand and safe terminals')
    from .support_critic import validate_options
    validate_options(args)
    if args.support_probe and (not args.support_critic or args.mode != 'characterize' or args.num_envs not in (1,2)):
        raise ValueError('Support probe requires 1/2env characterization')
    validate_evaluation_protocol(args)
    validate_collector(args)
    from .stand_diagnostic import diagnostic_horizon
    episode_seconds = diagnostic_horizon(args)
    initialization = velocity_initialization(args)
    if initialization is None and args.entropy_coef != .005 and (args.mode not in ('train', 'characterize', 'supported-hip', 'supported-hip-counterfactual') or not args.checkpoint or not args.safe_terminal):
        raise ValueError('Entropy intervention requires explicit trained checkpoint and safe-terminal training')
    if args.native_video:
        args.enable_cameras = True
        args.visualizer = ['kit']
    Path('native.pid').write_text(str(os.getpid()))
    from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext
    with SimulationAppContext(args):
        import torch
        import numpy as np
        from isaaclab_rl.rsl_rl import RslRlVecEnvWrapper, create_rsl_rl_runner, handle_deprecated_rsl_rl_cfg, check_rsl_rl_version
        from .rl_task import make_env
        from .rl_config import WheelPPOCfg
        from .rl_audit import LearningAudit, save
        from .resume import rng_state, restore_rng, verify_update_replay, validate_contract, load_compatible
        random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
        agent = handle_deprecated_rsl_rl_cfg(WheelPPOCfg(), check_rsl_rl_version())
        if args.support_critic:
            agent.obs_groups = {'actor':['policy'], 'critic':['critic']}
        agent.device = args.device
        agent.seed = args.seed
        agent.algorithm.entropy_coef = args.entropy_coef
        algorithm_config = agent.to_dict()['algorithm']
        algorithm_resume = None
        env = make_env(args.num_envs, args.seed, args.stage, args.native_video, args.safe_terminal, args.balance_objective, args.wheel_control, args.support_critic,
                       episode_seconds=episode_seconds)
        from .velocity import training_contract
        contract = training_contract(3 if args.balance_objective == 'lateral-v1' else 2 if args.safe_terminal else 1,
                                    args.stage, env.step_dt, args.wheel_control)
        if args.support_critic:
            from .support_critic import contract as support_contract
            contract = support_contract()
        lineage = initialization
        audit = None
        transitions = None
        mechanics = None
        result = {'args': vars(args), 'execution_error': None, 'scope': 'bounded wheel RL pilot, no locomotion acceptance'}
        try:
            wrapped = RslRlVecEnvWrapper(env, clip_actions=1.)
            audit = LearningAudit(env, args.trace_stride)
            if args.mechanics or args.mode == 'authority':
                from .authority import install_mechanics
                mechanics = install_mechanics(audit)
            from .training_metrics import retain_trace, gradient_summary, rollout_summary, tensor_summary
            transitions = Path('transitions.jsonl').open('w', buffering=1)
            original_step = wrapped.step
            def checked_step(action):
                obs, reward, done, extra = original_step(action)
                if not all(bool(torch.isfinite(value).all()) for value in obs.values()) or not bool(torch.isfinite(reward).all()):
                    raise RuntimeError('Nonfinite observation/reward cannot enter PPO')
                failed = env.green_last_native_failure
                timeouts = extra.get('time_outs', torch.zeros_like(done))
                if bool((failed & (~done.bool() | timeouts.bool())).any()):
                    raise AssertionError('Native failure must terminate without timeout bootstrap')
                if retain_trace(audit.controls-1, args.trace_stride, getattr(env, 'green_phase', 'debug'), bool(done.any())):
                    transitions.write(json.dumps(dict(control=audit.controls-1,
                    phase=getattr(env, 'green_phase', 'debug'), reward=reward.cpu().tolist(),
                    done=done.cpu().tolist(), native_failure=failed.cpu().tolist(),
                    timeout=timeouts.cpu().tolist(), age_after=env.episode_length_buf.cpu().tolist(),
                    observation_reward_finite=True))+'\n')
                return obs, reward, done, extra
            wrapped.step = checked_step
            save('config.json', {'args': vars(args), 'agent': agent.to_dict(), 'env': env.cfg.to_dict(), 'training_contract': contract,
                'versions': {n: importlib.metadata.version(n) for n in ('torch', 'rsl-rl-lib', 'isaaclab', 'isaacsim')}})
            if args.mode == 'authority':
                from .authority import measure_authority
                result['authority'] = measure_authority(wrapped, audit, args.seed)
                result['reset_isolation'] = audit.reset_check()
            elif args.mode == 'debug':
                # Deterministic analytic probes only validate action dispatch, never count as a policy.
                from .motor import Motor
                native_motor = env.scene['robot'].actuators['wheel_motor']
                for command in (-999., -1., 0., 1., 999.):
                    for speed in (-21., -20., -10., 0., 10., 20., 21.):
                        observed = native_motor._clip_effort(torch.full((env.num_envs, 2), command, device=env.device),
                            torch.full((env.num_envs, 2), speed, device=env.device))
                        assert torch.allclose(observed, torch.full_like(observed, Motor().limit(command, speed)))
                try:
                    native_motor._clip_effort(torch.full((env.num_envs, 2), float('nan'), device=env.device),
                        torch.zeros((env.num_envs, 2), device=env.device))
                except ValueError:
                    result['nonfinite_motor_command_rejected'] = True
                else:
                    raise AssertionError('Motor accepted NaN')
                audit.motor_calls = 0
                audit.max_power = 0.
                for step in range(120):
                    action = torch.zeros((env.num_envs, 43), device=env.device)
                    action[:, -2:] = .2 if step % 40 < 20 else -.2
                    wrapped.step(action)
                result['reset_isolation'] = audit.reset_check()
                try:
                    env.scene['robot'].write_root_pose_to_sim_index(root_pose=env.scene['robot'].data.root_pose_w.torch)
                except RuntimeError:
                    result['root_write_guard'] = True
                else:
                    raise AssertionError('Root write guard absent')
            else:
                runner = create_rsl_rl_runner(wrapped, agent, log_dir=str(Path('checkpoints').resolve()))
                if args.mode in ('supported-hip', 'supported-hip-counterfactual'):
                    from .supported_hip import run
                    result['supported_hip'] = run(wrapped, runner, audit, args, contract)
                    result['optimizer_steps'] = 0
                    result['reset_isolation'] = audit.reset_check()
                    return
                if args.mode == 'compare':
                    from .policy_diagnostic import compare_policies
                    save('comparison.json', compare_policies(wrapped, runner, audit, args, contract))
                    result['optimizer_steps'] = 0
                    result['reset_isolation'] = audit.reset_check()
                    return
                if args.checkpoint:
                    if args.migrate_support_critic:
                        from .support_critic import migrate, PARENT_SHA
                        if hashlib.sha256(Path(args.checkpoint).read_bytes()).hexdigest() != PARENT_SHA:
                            raise ValueError('Migration requires exact declared 705-update parent')
                        parent = torch.load(args.checkpoint, weights_only=False, map_location=env.device)
                        from tensordict import TensorDict
                        migration_obs = TensorDict(env.observation_manager.compute(), batch_size=[env.num_envs])
                        algorithm_resume = migrate(runner.alg, parent, contract, algorithm_config, migration_obs)
                        runner.current_learning_iteration = parent['iter']
                        info = parent['infos']
                        save('migration-proof.json', algorithm_resume)
                    elif args.actor_transfer:
                        from .resume import transfer_actor
                        parent = torch.load(args.checkpoint, weights_only=False, map_location=env.device)
                        algorithm_resume = transfer_actor(runner.alg, parent, contract, algorithm_config)
                        info = parent['infos']
                        torch.save(dict(algorithm=runner.alg.save(), protocol=algorithm_resume), 'transfer-state.pt')
                    else:
                        info = load_compatible(runner, args.checkpoint, contract)
                        validate_contract(info, contract)
                    if args.mode == 'train' and not args.actor_transfer and not args.migrate_support_critic:
                        from .resume import algorithm_change
                        previous = info.get('algorithm_config')
                        if previous is None:
                            parent = Path(args.checkpoint).resolve().parent
                            config_path = parent/'config.json'
                            if not config_path.exists():
                                config_path = parent.parent/'config.json'
                            previous = json.loads(config_path.read_text())['agent']['algorithm']
                        algorithm_resume = algorithm_change(previous, algorithm_config,
                                                            allow_entropy_change=args.entropy_coef == 0.)
                    if args.mode == 'train':
                        algorithm_resume['parent_checkpoint_sha256'] = hashlib.sha256(Path(args.checkpoint).read_bytes()).hexdigest()
                        algorithm_resume['algorithm_config'] = algorithm_config
                        save('resume-protocol.json', algorithm_resume)
                    if not args.actor_transfer:
                        runner.current_learning_iteration += 1  # upstream saved iter is zero-based
                    env.seed(args.seed)
                    wrapped.reset()  # documented new-episode resume, never restore PhysX contacts
                if args.checkpoint:
                    lineage = info.get('lineage')
                if initialization is not None:
                    torch.save(dict(algorithm=runner.alg.save(), rng=rng_state()), 'initial-state.pt')
                    initialization['initial_state_sha256'] = hashlib.sha256(Path('initial-state.pt').read_bytes()).hexdigest()
                    save('initialization.json', initialization)
                if args.support_critic:
                    from .support_critic import verify_native
                    result['support_native'] = verify_native(wrapped, runner, audit, probe=args.support_probe)
                    if args.support_probe:
                        result['optimizer_steps'] = 0
                        result['reset_isolation'] = audit.reset_check()
                        return
                if args.mode == 'characterize':
                    if args.diagnostic_stand_seconds:
                        result['diagnostic'] = dict(scope='DIAGNOSTIC only; no full29 acceptance',
                            timeout_seconds=episode_seconds, training_timeout_seconds=5.,
                            intervention='episode TIMEOUT only; parent actor/critic/Adam/statistics frozen')
                    if args.matched_evaluation:
                        from .evaluation import frozen_balance
                        save('characterization.json', frozen_balance(wrapped, runner, audit, args.seed, contract))
                    else:
                        save('characterization.json', measure_balance(wrapped, runner, args.seed, 'characterization'))
                    result['checkpoint_sha256'] = hashlib.sha256(Path(args.checkpoint).read_bytes()).hexdigest()
                    result['optimizer_steps'] = 0
                    result['reset_isolation'] = audit.reset_check()
                    try:
                        env.scene['robot'].write_root_pose_to_sim_index(root_pose=env.scene['robot'].data.root_pose_w.torch)
                    except RuntimeError:
                        result['root_write_guard'] = True
                    else:
                        raise AssertionError('Root write guard absent')
                    return
                baseline = None
                if not args.matched_evaluation:
                    baseline = measure_balance(wrapped, runner, args.seed, 'baseline')
                    save('baseline.json', baseline)
                env.green_phase = 'train'
                env.seed(args.seed)
                wrapped.reset()
                if args.checkpoint:
                    restore_rng(info['rng'])
                if args.support_critic:
                    torch.save(dict(algorithm=runner.alg.save(), rng=rng_state(), observations=wrapped.get_observations()), 'before-training.pt')
                optimizer_steps = [0]
                gradients = []
                kl_values = []
                original_kl = runner.alg.actor.get_kl_divergence
                def measured_kl(*values):
                    kl = original_kl(*values)
                    kl_values.append(float(kl.mean()))
                    if not bool(torch.isfinite(kl).all()):
                        raise RuntimeError('Nonfinite PPO KL')
                    return kl
                runner.alg.actor.get_kl_divergence = measured_kl
                def before_step(optimizer, *_):
                    gradients.append({name: gradient_summary(model.parameters())
                                      for name, model in (('actor', runner.alg.actor), ('critic', runner.alg.critic))})
                gradient_hook = runner.alg.optimizer.register_step_pre_hook(before_step)
                def counted(optimizer, *_):
                    optimizer_steps[0] += 1
                    result['optimizer_steps'] = optimizer_steps[0]
                    for group in optimizer.param_groups:
                        for parameter in group['params']:
                            assert bool(torch.isfinite(parameter).all())
                hook = runner.alg.optimizer.register_step_post_hook(counted)
                before = {k: v.detach().clone() for k, v in runner.alg.actor.named_parameters()}
                from .lifecycle import UpdateBoundary, SafeTrainingStop, atomic_save
                boundary = UpdateBoundary(args.training_deadline_epoch) if args.training_deadline_epoch else None
                start_iteration = runner.current_learning_iteration
                result['planned_updates'] = args.iterations
                result['safe_budget_stop'] = False
                original_update = runner.alg.update
                updates = [0]
                curve = Path('updates.jsonl').open('w')
                def measured_update():
                    started = time.monotonic()
                    updates[0] += 1
                    gradients.clear(); kl_values.clear()
                    sampled = rollout_summary(runner.alg)
                    if updates[0] == 1:
                        torch.save(dict(algorithm=runner.alg.save(), storage=runner.alg.storage, rng=rng_state()),
                                   'first-rollout.pt')
                    if updates[0] == args.iterations:
                        loss, replay = verify_update_replay(runner.alg, original_update)
                        save('resume-update-replay.json', replay)
                    else:
                        loss = original_update()
                    result['completed_updates'] = updates[0]
                    training_episodes = [row for row in audit.episodes if row['phase'] == 'train']
                    ages = torch.tensor([row['age_s'] for row in training_episodes])
                    measurement = dict(rollout=sampled, kl=kl_values, gradients=gradients,
                        learning_rate=runner.alg.learning_rate, update_wall_s=time.monotonic()-started,
                        episode_age_quantiles=torch.quantile(ages, torch.tensor([.1,.5,.9])).tolist() if ages.numel() else [],
                        native_failures=sum(audit.failure_counts), timeouts=sum(audit.timeouts),
                        action_entropy=tensor_summary(runner.alg.actor.output_entropy),
                        gaussian_std=tensor_summary(runner.alg.actor.output_std),
                        normalizer_mean=tensor_summary(runner.alg.actor.obs_normalizer._mean),
                        normalizer_std=tensor_summary(runner.alg.actor.obs_normalizer._std))
                    curve.write(json.dumps({'update': updates[0], 'loss': loss, 'optimizer_steps': optimizer_steps[0],
                        'episodes': len(audit.episodes), 'falls': list(audit.falls), 'measurement': measurement})+'\n')
                    curve.flush()
                    print(json.dumps(dict(progress_update=updates[0], samples=sampled['samples'],
                        lr=runner.alg.learning_rate, age_quantiles=measurement['episode_age_quantiles'],
                        failures=measurement['native_failures'], timeouts=measurement['timeouts'])), flush=True)
                    if boundary:
                        # Native runner sets iter only AFTER update() returns. This save is after full Adam.
                        runner.current_learning_iteration = start_iteration+updates[0]-1
                        boundary.completed(lambda: runner.save('checkpoint.pt'))
                    return loss
                runner.alg.update = measured_update
                original_save = runner.save
                def recoverable_save(path, infos=None):
                    details = dict(infos or {})
                    details.update(training_contract=contract, rng=rng_state(), optimizer_steps_this_run=optimizer_steps[0],
                        updates_completed_this_run=updates[0], resume_semantics='model/Adam/RNG; new episode on restart',
                        algorithm_config=algorithm_config, algorithm_resume=algorithm_resume, lineage=lineage)
                    atomic_save(path, lambda temporary: original_save(temporary, infos=details))
                    result['saved_updates'] = updates[0]
                runner.save = recoverable_save
                try:
                    runner.learn(num_learning_iterations=args.iterations)
                except SafeTrainingStop:
                    result['safe_budget_stop'] = True
                    runner.logger.stop_logging_writer()
                curve.close()
                hook.remove()
                gradient_hook.remove()
                result['optimizer_steps'] = optimizer_steps[0]
                result['completed_updates'] = updates[0]
                learned = dict(runner.alg.actor.named_parameters())
                result['actor_changed'] = any(not torch.equal(v, learned[k]) for k, v in before.items())
                assert optimizer_steps[0] > 0 and result['actor_changed']
                rng = rng_state()
                runner.save('checkpoint.pt', infos={'rng': rng, 'updates_completed_this_run': updates[0],
                    'optimizer_steps_this_run': optimizer_steps[0],
                    'resume_semantics': 'optimizer/model restart at NEW episode; no PhysX contact-cache continuation'})
                validate_contract(torch.load('checkpoint.pt', weights_only=False, map_location='cpu')['infos'], contract)
                result['checkpoint_compatibility'] = True
                if not args.matched_evaluation:
                    save('after-pilot.json', measure_balance(wrapped, runner, args.seed, 'after-pilot'))
                result['checkpoint_sha256'] = hashlib.sha256(Path('checkpoint.pt').read_bytes()).hexdigest()
                result['reset_isolation'] = audit.reset_check()
                try:
                    env.scene['robot'].write_root_pose_to_sim_index(root_pose=env.scene['robot'].data.root_pose_w.torch)
                except RuntimeError:
                    result['root_write_guard'] = True
                else:
                    raise AssertionError('Root write guard absent')
        except Exception as error:
            result['execution_error'] = repr(error)
            raise
        finally:
            if transitions:
                transitions.close()
            if mechanics:
                mechanics.close()
            if audit:
                result['physics'] = audit.close()
            env.close()
            if args.native_video:
                result['video_files'] = {str(p): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in Path('video').glob('*.mp4')}
                if not result['video_files'] and result['execution_error'] is None:
                    result['execution_error'] = 'Requested native video was not produced'
                    save('result.json', result)
                    raise RuntimeError(result['execution_error'])
            save('result.json', result)


if __name__ == '__main__':
    main()
