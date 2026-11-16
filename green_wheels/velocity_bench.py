"""Predeclared bounded actuator fixture and untrained freebase diagnostics; ZERO RL."""
import argparse
import os
from pathlib import Path


def collider_settings():
    import carb
    from omni.physx.bindings import _physx
    from isaaclab.sim.utils import get_current_stage
    from pxr import Usd, UsdPhysics
    from .rl_audit import save
    key = _physx.SETTING_COLLISION_APPROXIMATE_CYLINDERS
    stage = get_current_stage()
    save('cylinder-settings.json', dict(setting=key, value=carb.settings.get_settings().get(key),
        default=carb.settings.get_settings().get(_physx.SETTING_COLLISION_APPROXIMATE_CYLINDERS_DEFAULT),
        binding_file=_physx.__file__,
        geometry_readback_candidates=[n for n in dir(_physx) if 'geometry' in n.lower() or 'shape' in n.lower()],
        collision_prims={str(p.GetPath()): p.GetTypeName() for p in
            Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies()) if p.HasAPI(UsdPhysics.CollisionAPI)},
        limit='Authored type/settings only; public articulation tensor API has no cooked shape geometry query. '
              'No analytic-cylinder proof or contact-impact causal attribution. No setting/geometry change.'))


def fixture(num_envs, device, interface_only=False, readback_only=False, coast=False, limiter=False):
    import torch
    import isaaclab.sim as sim_utils
    from isaaclab.assets import ArticulationCfg
    from isaaclab.scene import InteractiveSceneCfg
    from isaaclab.envs import ManagerBasedRLEnv, ManagerBasedRLEnvCfg, mdp
    from isaaclab.managers import ObservationGroupCfg, ObservationTermCfg, EventTermCfg, TerminationTermCfg
    from isaaclab.utils import configclass
    from isaaclab_physx.physics import PhysxCfg
    from .model import spawn_bench
    from .actuator import WheelVelocityMotorCfg, WheelMotorCfg
    from .velocity_action import WheelSpeedActionCfg
    from .velocity import velocity_effort
    from .motor import Motor
    from .rl_audit import save

    def damping_negative_control(env, env_ids):
        from pxr import PhysxSchema
        from isaaclab.sim.utils import get_current_stage
        # Lab prestartup runs after Scene clones, before first sim.reset().
        wheel = get_current_stage().GetPrimAtPath('/World/envs/env_1/Bench/bench_wheel')
        assert wheel
        PhysxSchema.PhysxRigidBodyAPI.Apply(wheel).CreateAngularDampingAttr(0.)

    @configclass
    class Scene(InteractiveSceneCfg):
        robot = ArticulationCfg(prim_path='{ENV_REGEX_NS}/Bench',
            spawn=sim_utils.CuboidCfg(size=(.1, .1, .1), func=spawn_bench),
            init_state=ArticulationCfg.InitialStateCfg(pos=(0., 0., 1.), joint_vel={'.*': 0. if limiter else (10. if coast else 20.)}),
            actuators={'wheel_motor': (WheelMotorCfg if limiter else WheelVelocityMotorCfg)(joint_names_expr=['.*wheel_joint'],
                stiffness=0., damping=0., actuator_effort_limit=30., joint_effort_limit=30.,
                actuator_velocity_limit=20., joint_velocity_limit=20.)})

    @configclass
    class Actions:
        wheel = WheelSpeedActionCfg(asset_name='robot', joint_names=['bench_wheel_joint'], preserve_order=True)

    @configclass
    class Obs:
        @configclass
        class Policy(ObservationGroupCfg):
            q = ObservationTermCfg(func=mdp.joint_pos)
            dq = ObservationTermCfg(func=mdp.joint_vel)
            concatenate_terms = True
        policy = Policy()

    @configclass
    class Events:
        reset = EventTermCfg(func=mdp.reset_scene_to_default, mode='reset')

    @configclass
    class Terms:
        time_out = TerminationTermCfg(func=mdp.time_out, time_out=True)

    @configclass
    class Cfg(ManagerBasedRLEnvCfg):
        scene = Scene(num_envs=num_envs, env_spacing=25., replicate_physics=False, clone_in_fabric=False)
        actions = Actions()
        observations = Obs()
        events = Events()
        terminations = Terms()
        rewards = {}
        episode_length_s = 5.
        decimation = 1
        sim = sim_utils.SimulationCfg(dt=.001, render_interval=20, physics=PhysxCfg(), use_newton_actuators=False)

    cfg = Cfg(); cfg.sim.device = device
    if coast:
        cfg.events.negative_control = EventTermCfg(func=damping_negative_control, mode='prestartup')
    if limiter:
        cfg.actions.wheel = mdp.JointEffortActionCfg(asset_name='robot',
            joint_names=['bench_wheel_joint'], scale=1., preserve_order=True)
    env = ManagerBasedRLEnv(cfg)
    stream = Path('fixture-native.jsonl').open('w', buffering=1)
    try:
        env.reset()
        r = env.scene['robot']; motor = r.actuators['wheel_motor']
        assert r.is_fixed_base and r.num_joints == 1
        inertia = r.data.body_inertia.torch[:, r.body_names.index('bench_wheel')]
        save('fixture-model.json', dict(scope='existing #28 fixed axle fixture ONLY, NOT fullGreen balance',
            inertia=inertia.cpu().tolist(), mass=r.data.body_mass.torch.cpu().tolist(),
            effort_limits=r.data.joint_effort_limits.torch.cpu().tolist(),
            velocity_limits=r.data.joint_vel_limits.torch.cpu().tolist()))
        assert abs(float(inertia.reshape(num_envs, -1)[0, 4])-.0324) < 1e-6
        collider_settings()
        from pxr import Usd, UsdPhysics, PhysxSchema
        from isaaclab.sim.utils import get_current_stage
        import warp as wp
        stage = get_current_stage()
        def cpu(value):
            return (value if isinstance(value, torch.Tensor) else wp.to_torch(value)).cpu().tolist()
        view = r.root_view
        definition = Usd.SchemaRegistry().FindAppliedAPIPrimDefinition('PhysxRigidBodyAPI')
        bodies = {}
        for prim in Usd.PrimRange.Stage(stage):
            if not prim.HasAPI(UsdPhysics.RigidBodyAPI):
                continue
            api = PhysxSchema.PhysxRigidBodyAPI(prim)
            attrs = {}
            for name in ('linearDamping', 'angularDamping'):
                attr = prim.GetAttribute('physxRigidBody:'+name)
                fallback = definition.GetAttributeFallbackValue('physxRigidBody:'+name)
                attrs[name] = dict(value=attr.Get() if attr else fallback,
                    authored=bool(attr and attr.HasAuthoredValueOpinion()), fallback=fallback)
            bodies[str(prim.GetPath())] = attrs
        parameters = dict(dt=env.physics_dt, bodies=bodies,
            inertia=cpu(view.get_inertias()), com_principal_frame=cpu(view.get_coms()),
            joint_space_inertia=cpu(view.get_generalized_mass_matrices()),
            armature=cpu(view.get_dof_armatures()), drive_damping=cpu(view.get_dof_dampings()),
            friction=cpu(view.get_dof_friction_properties()),
            usd_joints={str(p.GetPath()): {a.GetName(): str(a.Get()) for a in p.GetAttributes()}
                for p in Usd.PrimRange.Stage(stage) if p.IsA(UsdPhysics.Joint)},
            damping_readback='Composed USD or shipped schema fallback; tensors expose no body damping getter. '
                'Native coast A/B required for causal evidence.')
        save('fixture-parameters.json', parameters)
        stage.GetRootLayer().Export('fixture-stage.usda')
        if readback_only:
            return
        from .fixture_energy import step_energy
        axis_inertia = parameters['inertia'][0][1][4]
        armature = parameters['armature'][0][0]
        assert all(v == 0. for row in parameters['friction'] for joint in row for v in joint)
        assert all(v == 0. for row in parameters['drive_damping'] for v in row)
        assert armature == 0.  # no unmodelled rotor inertia
        assert all(frame == [0., 0., 0., 0., 0., 0., 1.]
                   for row in parameters['com_principal_frame'] for frame in row)
        rates = [parameters['bodies'][f'/World/envs/env_{i}/Bench/bench_wheel']
                 ['angularDamping']['value'] for i in range(num_envs)]
        if limiter:
            assert num_envs == 2
            records = []; residual = [0., 0.]
            for step in range(3):
                pre = r.data.joint_vel.torch.clone()
                requested = torch.tensor([[999.], [-999.]], device=env.device)*(1. if step < 2 else -1.)
                env.step(requested)
                post = r.data.joint_vel.torch.clone()
                actual = motor.applied_effort.clone()
                expected = torch.tensor([[Motor().limit(float(t), float(v))] for t, v in
                    zip(requested.flatten(), pre.flatten())], device=env.device)
                assert torch.allclose(actual, expected, atol=1e-5, rtol=0.)
                assert torch.equal(actual, r.data.applied_torque.torch)
                assert bool((pre.abs() <= 20.).all() & (post.abs() <= 20.).all())
                for i in range(2):
                    residual[i] += step_energy(float(pre[i, 0]), float(post[i, 0]), float(actual[i, 0]),
                        env.physics_dt, axis_inertia, armature, rates[i])['residual_j']
                records.append(dict(pre=pre.cpu().tolist(), post=post.cpu().tolist(),
                    requested=requested.cpu().tolist(), applied=actual.cpu().tolist()))
            result = dict(scope='direct-torque fixture diagnostic, NOT velocity controller/policy',
                records=records, residual_j=residual, initial_speed=0.)
            save('limiter-result.json', result)
            assert records[0]['applied'] == [[30.], [-30.]] and max(map(abs, residual)) <= .02
            result['pass'] = True; save('limiter-result.json', result)
            return
        if coast:
            assert num_envs == 2 and rates[0] > 0 and rates[1] == 0.
            residual = [0., 0.]; peak_error = [0., 0.]; max_torque = 0.
            initial = r.data.joint_vel.torch.clone()
            for step in range(500):
                pre = r.data.joint_vel.torch.clone()
                env.step(pre/20.)
                post = r.data.joint_vel.torch.clone()
                torque = motor.applied_effort.clone()
                max_torque = max(max_torque, float(torque.abs().max()))
                predicted = [float(initial[i, 0])*(1.-rates[i]*env.physics_dt)**(step+1)
                             for i in range(num_envs)]
                for i in range(num_envs):
                    ledger = step_energy(float(pre[i, 0]), float(post[i, 0]), float(torque[i, 0]),
                        env.physics_dt, axis_inertia, armature, rates[i])
                    residual[i] += ledger['residual_j']
                    peak_error[i] = max(peak_error[i], abs(float(post[i, 0])-predicted[i]))
                stream.write(__import__('json').dumps(dict(step=step, pre_dq=pre.cpu().tolist(),
                    post_dq=post.cpu().tolist(), applied_nm=torque.cpu().tolist(), predicted=predicted))+'\n')
            result = dict(scope='fixture coast A/B ONLY, not product/Green damping change',
                rates=rates, initial=initial.cpu().tolist(), final=post.cpu().tolist(),
                predicted=predicted, max_speed_error=peak_error, residual_j=residual, max_torque_nm=max_torque)
            save('coast-result.json', result)
            assert max(peak_error) <= .005 and max(map(abs, residual)) <= .02 and max_torque < 2e-6
            result['pass'] = True; save('coast-result.json', result)
            return
        from isaaclab.utils.types import ArticulationActions
        def compute(ref, speed, effort=0.):
            v = torch.full((num_envs, 1), speed, device=env.device)
            action = ArticulationActions(joint_positions=torch.zeros_like(v),
                joint_velocities=torch.full_like(v, ref), joint_efforts=torch.full_like(v, effort))
            return motor.compute(action, torch.zeros_like(v), v)
        for speed in (-10., 10.):
            for request in (-999., 999.):
                actual = motor._clip_effort(torch.full((num_envs, 1), request, device=env.device),
                    torch.full((num_envs, 1), speed, device=env.device))
                expected = Motor().limit(request, speed)
                assert bool((actual == expected).all())
        for speed in (-21., 21.):
            output = compute(0., speed)
            assert output.joint_positions is None and output.joint_velocities is None
            assert bool((output.joint_efforts*speed < 0.).all())
        rejected = []
        for label, args in [('nan', (float('nan'), 0.)), ('nonfinite-state', (0., float('inf'))),
                            ('out-of-bound', (20.01, 0.)), ('effort-bypass', (0., 0., 1.))]:
            try:
                compute(*args)
            except ValueError:
                rejected.append(label)
            else:
                raise AssertionError('Native actuator accepted '+label)
        if interface_only:
            # Public native action/actuator interfaces, no physics rollout or gate retry.
            term = env.action_manager.get_term('wheel')
            term.process_actions(torch.full((num_envs, 1), .4, device=env.device))
            term.apply_actions()
            before = r.data.joint_vel_target.torch.clone()
            term.reset(torch.tensor([0], device=env.device))
            assert bool((term.raw_actions[0] == 0.).all())
            assert bool((term.processed_actions[0] == 0.).all())
            assert bool((r.data.joint_vel_target.torch[0] == 0.).all())
            assert torch.equal(r.data.joint_vel_target.torch[1:], before[1:])
            assert torch.equal(term.processed_actions[1:], torch.full_like(term.processed_actions[1:], 8.))
            try:
                term.process_actions(torch.full((num_envs, 1), float('nan'), device=env.device))
            except ValueError:
                pass
            else:
                raise AssertionError('Action accepted NaN')
            # The controller's legal trajectories need not activate clipping. Check
            # the unchanged final physical limiter separately with synthetic input.
            clipped = motor._clip_effort(torch.full_like(before, 999.), torch.full_like(before, 10.))
            assert torch.equal(clipped, torch.full_like(before, 15.))
            save('interface-unit-result.json', dict(rejected=rejected, selected_reset=True,
                neighbor_target_unchanged=True, final_motor_synthetic_saturation_nm=15.,
                scope='native API unit checks on #28 fixture; ZERO rollout steps, not fullGreen isolation/physics gate',
                original_fixture_gate='FAIL retained; no physical saturation; not reclassified'))
            return
        metrics = dict(max_impulse_error_nm=0., max_buffer_error_nm=0., max_envelope_error_nm=0.,
            max_positive_power_w=0., max_abs_torque_nm=0., max_abs_speed=0.,
            max_energy_work_error_j=0., positive_work_j=0., negative_work_j=0.,
            saturation_substeps=0, rejected=rejected, segments=[])
        cumulative_energy_residual = [0.]*num_envs
        raw_energy_residual = [0.]*num_envs
        passive_work = [0.]*num_envs
        references = [0., 2., -2., 8., -8., 0., 20., -20., 0.]
        for segment, ref in enumerate(references):
            initial = r.data.joint_vel.torch.clone()
            predicted = initial.clone()
            analytic_error = 0.
            for step in range(350):
                pre = r.data.joint_vel.torch.clone()
                env.step(torch.full((num_envs, 1), ref/20., device=env.device))
                post = r.data.joint_vel.torch.clone()
                q = r.data.joint_pos.torch
                command = velocity_effort(torch.full_like(pre, ref), pre)
                torque = motor.applied_effort.clone()
                expected = torch.tensor([[Motor().limit(float(c), float(v))] for c, v in
                    zip(command.flatten(), pre.flatten())], device=env.device)
                buffer_error = float((r.data.applied_torque.torch-torque).abs().max())
                envelope_error = float((torque-expected).abs().max())
                work = torque*(pre+post)*.5*.001
                delta_energy = .5*.0324*(post.square()-pre.square())
                impulse_error = float((.0324*(post-pre)/.001-torque).abs().max())
                power = torque*pre
                assert bool(torch.isfinite(torch.cat((q, pre, post, command, torque, work), -1)).all())
                metrics['max_buffer_error_nm'] = max(metrics['max_buffer_error_nm'], buffer_error)
                metrics['max_envelope_error_nm'] = max(metrics['max_envelope_error_nm'], envelope_error)
                metrics['max_positive_power_w'] = max(metrics['max_positive_power_w'], float(power.max()))
                metrics['max_abs_torque_nm'] = max(metrics['max_abs_torque_nm'], float(torque.abs().max()))
                metrics['max_abs_speed'] = max(metrics['max_abs_speed'], float(post.abs().max()))
                metrics['positive_work_j'] += float(work.clamp_min(0.).sum())
                metrics['negative_work_j'] += float(work.clamp_max(0.).sum())
                metrics['saturation_substeps'] += int(((command-torque).abs() > 1e-5).any())
                if segment or step:  # initial overspeed may engage solver speed clamp
                    metrics['max_impulse_error_nm'] = max(metrics['max_impulse_error_nm'], impulse_error)
                    metrics['max_energy_work_error_j'] = max(metrics['max_energy_work_error_j'],
                        float((delta_energy-work).abs().max()))
                    for i in range(num_envs):
                        ledger = step_energy(float(pre[i, 0]), float(post[i, 0]), float(torque[i, 0]),
                            env.physics_dt, axis_inertia, armature, rates[i])
                        cumulative_energy_residual[i] += ledger['residual_j']
                        raw_energy_residual[i] += ledger['kinetic_delta_j']-ledger['motor_work_j']
                        passive_work[i] += ledger['passive_work_j']
                predicted += .001/.0324 * torch.tensor([[Motor().limit(float(.648*(ref-v)), float(v))]
                    for v in predicted.flatten()], device=env.device)
                analytic_error = max(analytic_error, float((post-predicted).abs().max()))
                stream.write(__import__('json').dumps(dict(segment=segment, step=step, reference=ref,
                    q=q.cpu().tolist(), pre_dq=pre.cpu().tolist(), post_dq=post.cpu().tolist(),
                    command_nm=command.cpu().tolist(), applied_nm=torque.cpu().tolist(),
                    power_w=power.cpu().tolist(), work_j=work.cpu().tolist(),
                    kinetic_delta_j=delta_energy.cpu().tolist(), impulse_error_nm=impulse_error))+'\n')
            row = dict(reference=ref, initial_speed=initial.cpu().tolist(), final_speed=post.cpu().tolist(),
                tracking_error=float((post-ref).abs().max()), analytic_error=analytic_error)
            metrics['segments'].append(row)
            metrics['cumulative_energy_work_residual_j'] = cumulative_energy_residual
            metrics['raw_energy_work_residual_j'] = raw_energy_residual
            metrics['passive_work_j'] = passive_work
            save('fixture-result.json', metrics)
            if 0 < segment < 6:
                assert row['tracking_error'] <= .15 and row['analytic_error'] <= .05, row
        assert metrics['max_impulse_error_nm'] <= .05, metrics
        assert metrics['max_energy_work_error_j'] <= .02
        assert metrics['max_buffer_error_nm'] <= 1e-5 and metrics['max_envelope_error_nm'] <= 1e-5
        assert metrics['max_abs_torque_nm'] <= 30.00001 and metrics['max_positive_power_w'] <= 150.001
        # Legal closed-loop saturation is analytically unreachable at this Kp.
        assert metrics['saturation_substeps'] == 0
        assert max(map(abs, cumulative_energy_residual)) <= .02
        metrics['pass'] = True
        save('fixture-result.json', metrics)
    finally:
        stream.close(); env.close()


def full_green(num_envs, device):
    import torch
    from .rl_task import make_env
    from .rl_audit import LearningAudit, save
    from .velocity import speed_reference
    from .velocity_action import WheelSpeedAction
    from .actuator import WheelVelocityMotor
    for interface, controls in [('torque', 60), ('velocity-v1', 120)]:
        root = Path.cwd(); Path(interface).mkdir(); os.chdir(interface)
        env = make_env(num_envs, 20261116, safe_terminal=True, wheel_control=interface)
        assert env.device == device
        audit = LearningAudit(env)
        native = Path('native-wheel-substeps.jsonl').open('w', buffering=1)
        motor = audit.robot.actuators['wheel_motor']
        original = motor.compute
        pending = {}
        work_totals = torch.zeros((num_envs, 2), device=env.device, dtype=torch.float64)
        original_update = audit.robot.update
        def update(dt):
            original_update(dt)
            if pending:
                pre = pending.pop('dq')
                torque = pending.pop('torque')
                post = audit.robot.data.joint_vel.torch[:, audit.wheels].clone()
                work = torque.double()*(pre.double()+post.double())*.5*dt
                assert bool(torch.isfinite(torch.cat((pre, post, torque), -1)).all())
                assert torch.allclose(audit.robot.data.applied_torque.torch[:, audit.wheels], torque,
                                      atol=1e-5, rtol=0.)
                work_totals.add_(work)
                native.write(__import__('json').dumps(dict(kind='post-step', pre_dq=pre.cpu().tolist(),
                    post_dq=post.cpu().tolist(), applied=torque.cpu().tolist(),
                    signed_joint_work_j=work.cpu().tolist(), dt=dt))+'\n')
        audit.robot.update = update
        def compute(action, joint_pos, joint_vel):
            q, dq = joint_pos, joint_vel
            reference = action.joint_velocities.clone() if action.joint_velocities is not None else None
            result = original(action, q, dq)
            pending.update(dq=dq.clone(), torque=motor.applied_effort.clone())
            native.write(__import__('json').dumps(dict(kind='dispatch',
                reference=reference.cpu().tolist() if reference is not None else None,
                q=q.cpu().tolist(), dq=dq.cpu().tolist(), command=motor.computed_effort.cpu().tolist(),
                applied=motor.applied_effort.cpu().tolist()))+'\n')
            return result
        motor.compute = compute
        try:
            env.reset(); collider_settings()
            if interface == 'velocity-v1':
                assert isinstance(motor, WheelVelocityMotor) and not motor.is_implicit_model
                term = env.action_manager.get_term('wheels')
                assert isinstance(term, WheelSpeedAction)
            for step in range(controls):
                action = torch.zeros((num_envs, 43), device=env.device)
                action[:, -2:] = [0., .1, -.1, 0.][min(step//30, 3)] if interface == 'velocity-v1' else .02
                _, _, terminated, truncated, _ = env.step(action)
                assert bool(torch.isfinite(env.obs_buf['policy']).all())
                if bool(terminated.any()):
                    assert not bool((env.green_last_native_failure & truncated).any())
            # Check action and target clearing without a subsequent process_actions.
            if interface == 'velocity-v1':
                term.process_actions(torch.full((num_envs, 2), .4, device=env.device)); term.apply_actions()
                before = term.processed_actions.clone()
                target_before = audit.robot.data.joint_vel_target.torch[:, audit.wheels].clone()
                term.reset(torch.tensor([0], device=env.device))
                assert bool((term.processed_actions[0] == 0.).all())
                assert bool((term.raw_actions[0] == 0.).all())
                assert bool((audit.robot.data.joint_vel_target.torch[0, audit.wheels] == 0.).all())
                assert torch.equal(term.processed_actions[1:], before[1:])
                assert torch.equal(audit.robot.data.joint_vel_target.torch[1:, audit.wheels], target_before[1:])
            reset_isolation = audit.reset_check()
            try:
                audit.robot.write_root_pose_to_sim_index(root_pose=audit.robot.data.root_pose_w.torch)
            except RuntimeError:
                root_guard = True
            else:
                raise AssertionError('Missing root guard')
            save('interface-result.json', dict(interface=interface, root_guard=root_guard,
                reset_isolation=reset_isolation, scope='untrained drive/hold diagnostic, not stand acceptance',
                optimizer_updates=0, signed_wheel_joint_work_j=work_totals.cpu().tolist(),
                energy_scope='Loaded wheel relative-joint actuator work. NOT isolated wheel kinetic closure: '
                    'base/legs/contact/gravity exchange energy; no fitted full-body dissipation.'))
        finally:
            native.close(); audit.close(); env.close(); os.chdir(root)


def main():
    from isaaclab.app import AppLauncher
    parser = argparse.ArgumentParser()
    AppLauncher.add_app_launcher_args(parser)
    parser.add_argument('--scope', choices=('fixture', 'full', 'interface-unit', 'fixture-readback', 'coast', 'limiter'), required=True)
    parser.add_argument('--num_envs', type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    Path('native.pid').write_text(str(os.getpid()))
    from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext
    with SimulationAppContext(args):
        if args.scope in ('fixture', 'interface-unit', 'fixture-readback', 'coast', 'limiter'):
            fixture(args.num_envs, args.device, args.scope == 'interface-unit', args.scope == 'fixture-readback', args.scope == 'coast', args.scope == 'limiter')
        else:
            full_green(args.num_envs, args.device)


if __name__ == '__main__':
    main()
