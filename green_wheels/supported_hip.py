"""Fixed supported hip closed-loop bench; no training or locomotion acceptance."""
import copy
import hashlib
import json
import math
from pathlib import Path
from statistics import median

PARENT_SHA = '8b457c68e997f7d73780c5f952cb205cff074896977a56f444cf909866770cd2'
HIPS = ('left_hip_roll_joint', 'right_hip_roll_joint')


def dispatch(raw, names, control, sign):
    """Add residual before interface clamp; previous-action obs sees this dispatch."""
    if (sign not in (-1, 0, 1) or not 0 <= control < 120 or len(names) != 41
            or len(set(names)) != 41 or any(n not in names for n in HIPS)
            or not raw or any(len(row) != 43 or not all(math.isfinite(v) for v in row) for row in raw)):
        raise ValueError('Finite 43-channel actions, unique leader mapping and fixed protocol required')
    ids = [names.index(name) for name in HIPS]
    return [[max(-1., min(1., v + (.05*sign if 80 <= control < 90 and j in ids else 0.)))
             for j, v in enumerate(row)] for row in raw]


def counterfactual_dispatch(raw, reference, names, control, sign):
    """Diagnostic ONLY: baseline action replay for 100ms, never state replay.

    Live inference still observes actual preceding dispatch, including reset zeros.
    All channels use baseline commands inside the window to remove parent response.
    """
    dispatch(raw, names, control, 0)  # validate live inference even when unused
    if len(reference) != len(raw):
        raise ValueError('Baseline reference must match the live environment batch')
    return dispatch(reference if 80 <= control < 90 else raw, names, control, sign)


def summarize(arms):
    """Only first attempts of the SAME env in all three arms can form a pair."""
    if len(arms) != 3:
        raise ValueError('Baseline, positive, negative arms required')
    complete = all(len(a['rows']) == 120 and [r['control'] for r in a['rows']] == list(range(120)) for a in arms)
    pairs = []
    for e in range(8):
        same_initial = all(a['initial'][e] == arms[0]['initial'][e] for a in arms)
        same_prefix = complete and all(a['rows'][k]['state'][e] == arms[0]['rows'][k]['state'][e]
                                       for a in arms for k in range(80))
        terminals = [sum(bool(r['done'][e]) for r in a['rows']) for a in arms]
        loaded = complete and all(all(f > 20. for f in a['rows'][79]['force_z'][e]) for a in arms)
        omega = [a['rows'][89]['omega_x'][e] for a in arms] if complete else []
        finite = complete and all(math.isfinite(v) for v in omega)
        valid = bool(complete and same_initial and same_prefix and loaded and finite and not any(terminals))
        pairs.append(dict(env=e, valid=valid, complete=complete, same_initial=same_initial,
            same_prefix=same_prefix, loaded=loaded, finite=finite, terminal_counts=terminals,
            plus_minus_baseline=omega[1]-omega[0] if valid else None,
            minus_minus_baseline=omega[2]-omega[0] if valid else None,
            half_difference=(omega[1]-omega[2])/2 if valid else None))
    deltas = [p['half_difference'] for p in pairs if p['valid']]
    consistent = max(sum(d > 0 for d in deltas), sum(d < 0 for d in deltas))
    magnitude = median(abs(d) for d in deltas) if deltas else None
    passed = len(deltas) >= 6 and consistent >= 6 and magnitude >= .03
    return dict(decision='PASS' if passed else 'FAIL', scope=__doc__, pairs=pairs,
                valid_pairs=len(deltas), consistent_sign_pairs=consistent,
                median_abs_half_difference=magnitude)


def run(wrapped, runner, audit, args, contract):
    """Fresh seeded resets only; parent recomputed every 10ms including feedback."""
    import torch
    import warp as wp
    from isaaclab.utils.math import quat_apply, quat_apply_inverse
    from .resume import tensor_error, validate_contract
    from .rl_audit import save
    env, robot = audit.env, audit.robot
    counterfactual = args.mode == 'supported-hip-counterfactual'
    assert (env.num_envs, args.seed, env.step_dt, env.physics_dt) == (8, 20261116, .01, .001)
    assert env.green_balance_objective == 'legacy' and contract['version'] == 2
    assert hashlib.sha256(Path(args.checkpoint).read_bytes()).hexdigest() == PARENT_SHA
    info = runner.load(args.checkpoint)
    validate_contract(info, contract)
    runner.alg.eval_mode()
    frozen = copy.deepcopy(runner.alg.save())
    policy = runner.get_inference_policy(device=env.device)
    names = env.green_embodiment.action_config.joints.joint_names
    order = robot.joint_ordering
    indices = list(order.user_to_backend_indices) if order else list(range(robot.num_joints))
    assert [robot.backend_joint_names[i] for i in indices] == list(robot.joint_names)
    body_indices = [robot.backend_body_names.index(n) for n in robot.body_names]
    local_com = robot.data.body_com_pose_b.torch[:, :, :3].clone()
    masses = robot.data.body_mass.torch.clone()
    old_sim_step, old_sample = env.sim.step, audit.sample
    arms, rows, baseline = [], [], []
    phase, control, native_step, recording = '', 0, 0, False
    cpu = lambda v: v.detach().cpu().tolist()
    def read(v):
        return v if isinstance(v, torch.Tensor) else wp.to_torch(v)
    def native():
        return dict(q=cpu(read(robot.root_view.get_dof_positions())[:, indices]),
                    dq=cpu(read(robot.root_view.get_dof_velocities())[:, indices]),
                    root_xyzw=cpu(read(robot.root_view.get_root_transforms())))
    def joined(values):
        return [sum((values[key][e] for key in values), []) for e in range(8)]
    def native_geometry():
        # Read backend directly: scene/data timestamps are not refreshed inside sim.step.
        pose = read(robot.root_view.get_link_transforms())[:, body_indices]
        root = read(robot.root_view.get_root_transforms())
        velocity = read(robot.root_view.get_root_velocities())
        quat = root[:, 3:]
        gravity = quat_apply_inverse(quat, torch.tensor([0., 0., -1.], device=env.device))
        com = ((pose[:, :, :3] + quat_apply(pose[:, :, 3:], local_com))*masses[:, :, None]).sum(1)/masses.sum(1, keepdim=True)
        relative = com-pose[:, audit.bodies, :3].mean(1)
        return dict(gravity_b=cpu(gravity), roll_from_gravity=cpu(torch.atan2(-gravity[:, 1], -gravity[:, 2])),
                    omega_b=cpu(quat_apply_inverse(quat, velocity[:, 3:])),
                    com_relative_axle_w=cpu(relative), com_relative_axle_b=cpu(quat_apply_inverse(quat, relative)),
                    com_w=cpu(com), root_velocity_w=cpu(velocity))
    with Path('supported-native.jsonl').open('w', buffering=1) as substeps, Path('supported-controls.jsonl').open('w', buffering=1) as trace:
        def step(*a, **kw):
            nonlocal native_step
            target = cpu(robot.data.joint_pos_target.torch)
            telemetry = cpu(robot.data.applied_torque.torch)
            old_sim_step(*a, **kw)  # includes existing raw 1ms q/dq failure latch
            if not recording:
                return
            forces = {}
            for side, mapping in zip(('left', 'right'), audit.maps):
                view = env.scene[side+'_contact'].contact_view
                forces[side] = {kind: cpu(read(getattr(view, 'get_net_'+kind+'_contact_forces')
                    (dt=1.)).reshape(8, 1, 3)[mapping, 0]) for kind in ('normal', 'friction')}
            substeps.write(json.dumps(dict(phase=phase, control=control, native_step=native_step,
                time_s=(native_step+1)*env.physics_dt, **native(), target=target,
                **(native_geometry() if counterfactual else {}),
                actuator_torque_telemetry=telemetry, wheel_impulse_ns=forces,
                failed=cpu(env.green_failures.failed)))+'\n')
            native_step += 1
        def sample(fallen):
            old_sample(fallen)
            if not recording:
                return
            pose = robot.data.body_link_pose_w.torch
            coms = pose[:, :, :3] + quat_apply(pose[:, :, 3:], robot.data.body_com_pose_b.torch[:, :, :3])
            mass = robot.data.body_mass.torch
            com = (coms*mass[:, :, None]).sum(1)/mass.sum(1, keepdim=True)
            force = torch.stack([env.scene[s+'_contact'].data.net_forces_w.torch[m, 0]
                                for s, m in zip(('left', 'right'), audit.maps)], 1)
            gravity = robot.data.projected_gravity_b.torch
            row = dict(control=control, phase=phase, time_s=(control+1)*env.step_dt,
                state=joined(dict(**native(), obs=cpu(env.obs_buf['policy']), action=cpu(env.action_manager.action))),
                force_z=cpu(force[:, :, 2]), omega_x=cpu(robot.data.root_ang_vel_b.torch[:, 0]),
                root_state_w=cpu(robot.data.root_state_w.torch), gravity_b=cpu(gravity),
                roll_from_gravity=cpu(torch.atan2(-gravity[:, 1], -gravity[:, 2])),
                com_relative_axle_w=cpu(com-pose[:, audit.bodies, :3].mean(1)),
                lateral_velocity_w=cpu(robot.data.root_lin_vel_w.torch[:, 1]),
                target=cpu(robot.data.joint_pos_target.torch), default_q=cpu(robot.data.default_joint_pos.torch),
                action=cpu(env.action_manager.action),
                fall=cpu(fallen), native_failure=cpu(env.green_failures.failed),
                timeout=cpu(env.termination_manager.get_term('timeout')))
            rows.append(row)
        env.sim.step, audit.sample = step, sample
        try:
            save('supported-protocol.json', dict(seed=args.seed, parent_sha256=PARENT_SHA, optimizer_updates=0,
                counterfactual=counterfactual,
                reference='baseline raw actions ALL43 channels only controls80..89; live actual obs otherwise' if counterfactual else 'live parent',
                acceptance='diagnostic only; .03 is historical research criterion, not physics impossibility or task acceptance',
                arms=[0, 1, -1], amplitude_rad=.0075, amplitude_normalized=.05, window_controls=[80, 90],
                controls=120, num_envs=8, physics_dt=env.physics_dt, control_dt=env.step_dt,
                required_valid_pairs=6, both_wheel_fz_gt_n=20, median_abs_half_difference_min=.03,
                omega_frame='body', root_transform_quaternion='XYZW', roll='atan2(-gravity_b.y,-gravity_b.z)',
                impulse_sample_interval_s=env.physics_dt, torque='implicit drive telemetry, NOT solver impulse',
                body_user_to_backend=body_indices, quaternion_convention='XYZW including quat_apply',
                action_path='reference_parent + residual, clamp[-1,1], wrapper clamp, native scale/default/physical clip',
                hip_channels=[names.index(n) for n in HIPS], user_to_backend=indices,
                effort_caps=cpu(robot.data.joint_effort_limits.torch), speed_caps=cpu(robot.data.joint_vel_limits.torch)))
            with torch.inference_mode():
                for arm, sign in enumerate((0, 1, -1)):
                    phase = env.green_phase = f'supported-{arm}'
                    recording = False
                    env.seed(args.seed)
                    obs, _ = wrapped.reset()
                    initial = dict(**native(), root_state_w=cpu(robot.data.root_state_w.torch), obs=cpu(obs['policy']))
                    save(phase+'-initial.json', initial)
                    rows, native_step = [], 0
                    recording = True
                    for control in range(120):
                        raw = policy(obs, stochastic_output=False)
                        raw_cpu = cpu(raw)
                        if arm == 0:
                            baseline.append(raw_cpu)
                        reference = baseline[control] if counterfactual and 80 <= control < 90 else raw_cpu
                        values = (counterfactual_dispatch(raw_cpu, reference, names, control, sign)
                                  if counterfactual else dispatch(raw_cpu, names, control, sign))
                        applied = torch.tensor(values, device=env.device, dtype=raw.dtype)
                        obs, _, done, extra = wrapped.step(applied)
                        row = rows[-1]
                        assert row['action'] == cpu(applied), 'Actual action dispatch differs from diagnostic command'
                        row.update(raw_parent=raw_cpu, reference_parent=reference, applied=cpu(applied), done=cpu(done),
                                   age_after=cpu(env.episode_length_buf), obs_after=cpu(obs['policy']))
                        trace.write(json.dumps(row)+'\n')
                        # Includes actual dispatch in next parent observation; reset rows correctly contain zero.
                        expected = applied.clone(); expected[done.bool()] = 0.
                        assert torch.equal(obs['policy'][:, -43:], expected)
                    recording = False
                    assert native_step == 1200
                    arms.append(dict(rows=rows, initial=joined(initial)))
                    assert tensor_error(frozen, runner.alg.save()) == 0., 'Frozen parent changed'
                    save('supported-progress.json', summarize(arms) if len(arms) == 3 else dict(completed_arms=len(arms)))
            result = summarize(arms)
            result.update(frozen_algorithm_error=tensor_error(frozen, runner.alg.save()), optimizer_updates=0)
            save('supported-result.json', result)
            return result
        finally:
            recording = False
            env.sim.step, audit.sample = old_sim_step, old_sample
