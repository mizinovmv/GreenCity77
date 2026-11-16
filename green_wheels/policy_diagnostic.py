"""Matched frozen policy diagnostics; no optimizer, state edits or acceptance claim."""
import copy
import hashlib
import json
from pathlib import Path

import torch

from .resume import tensor_error, validate_contract


def compare_policies(wrapped, runner, audit, args, contract):
    from .rl_audit import save
    from .train import measure_balance
    from isaaclab.utils.math import quat_apply
    import warp as wp

    env = wrapped.unwrapped
    robot = env.scene['robot']
    order = robot.joint_ordering
    indices = list(order.user_to_backend_indices) if order else list(range(robot.num_joints))
    assert [robot.backend_joint_names[i] for i in indices] == list(robot.joint_names)
    result = dict(scope=__doc__, seed=args.seed, controls_per_arm=env.max_episode_length,
                  optimizer_steps=0, arms=[], joint_user_to_backend=indices)
    initial = None
    old_step, old_sample = wrapped.step, audit.sample
    log = Path('policy-diagnostic.jsonl').open('w', buffering=1)

    def cpu(x):
        return x.detach().cpu().tolist()

    def read(x):
        return x if isinstance(x, torch.Tensor) else wp.to_torch(x)

    def sample(fallen):
        # Called before native autoreset, at the same control as physics.jsonl.
        poses = robot.data.body_link_pose_w.torch
        local = robot.data.body_com_pose_b.torch[:, :, :3]
        body_com = poses[:, :, :3] + quat_apply(poses[:, :, 3:], local)
        mass = robot.data.body_mass.torch
        com = (body_com*mass[:, :, None]).sum(1)/mass.sum(1, keepdim=True)
        wheel = poses[:, audit.bodies, :3]
        log.write(json.dumps(dict(phase=env.green_phase, control=audit.controls,
            com_w=cpu(com), wheel_centres_w=cpu(wheel),
            com_minus_mean_axle=cpu(com-wheel.mean(1)),
            target=cpu(robot.data.joint_pos_target.torch),
            target_minus_q=cpu(robot.data.joint_pos_target.torch-robot.data.joint_pos.torch),
            torque=cpu(robot.data.applied_torque.torch)))+'\n')
        old_sample(fallen)

    def step(action):
        nonlocal initial
        if int(env.episode_length_buf.max()) == 0 and initial is None:
            # Raw backend q/dq/root BEFORE the first action/physics control.
            initial = dict(q=cpu(read(robot.root_view.get_dof_positions())[:, indices]),
                dq=cpu(read(robot.root_view.get_dof_velocities())[:, indices]),
                root=cpu(read(robot.root_view.get_root_transforms())),
                obs=cpu(env.obs_buf['policy']))
        obs, reward, done, extra = old_step(action)
        terms = {name: cpu(env.reward_manager._step_reward[:, i]*env.step_dt)
                 for i, name in enumerate(env.reward_manager.active_terms)}
        log.write(json.dumps(dict(phase=env.green_phase, control=audit.controls-1,
            raw_action=cpu(action), reward=cpu(reward), reward_terms=terms,
            observation_finite=bool(torch.isfinite(obs['policy']).all())))+'\n')
        return obs, reward, done, extra

    wrapped.step, audit.sample = step, sample
    try:
        reference = None
        for checkpoint in (args.checkpoint, args.comparison_checkpoint):
            for stochastic in (False, True):
                info = runner.load(checkpoint)
                validate_contract(info, contract)
                runner.alg.eval_mode()
                before = copy.deepcopy(runner.alg.save())
                initial = None
                phase = f'compare-{len(result["arms"])}'
                outcome = measure_balance(wrapped, runner, args.seed, phase,
                                          stochastic=stochastic, fixed_horizon=True)
                assert initial is not None
                if reference is None:
                    reference = initial
                errors = {k: float((torch.tensor(initial[k])-torch.tensor(reference[k])).abs().max())
                          for k in initial}
                assert max(errors.values()) == 0., f'Initial state mismatch: {errors}'
                error = tensor_error(before, runner.alg.save())
                assert error == 0., 'Frozen diagnostic changed model/normalizer/optimizer'
                save(phase+'-initial.json', initial)
                arm = dict(outcome, phase=phase, checkpoint=str(checkpoint),
                    checkpoint_sha256=hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest(),
                    stochastic=stochastic, initial_state_max_errors=errors,
                    frozen_algorithm_max_error=error)
                result['arms'].append(arm)
                save('comparison-progress.json', result)
    finally:
        wrapped.step, audit.sample = old_step, old_sample
        log.close()
    return result
