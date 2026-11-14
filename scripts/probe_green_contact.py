"""Two-env diagnostic setup and joint actuation; never walking or collection success."""
import argparse
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from isaaclab.app import AppLauncher

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cache', required=True)
parser.add_argument('--output', required=True)
parser.add_argument('--candidate', action='store_true', required=True)
AppLauncher.add_app_launcher_args(parser)
args = parser.parse_args()
from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext
with SimulationAppContext(args):
    import torch
    from pxr import Usd, UsdPhysics
    from isaaclab.sim.utils import get_current_stage
    from isaaclab_arena.environments.isaaclab_arena_environment import IsaacLabArenaEnvironment
    from isaaclab_arena.environments.arena_env_builder import ArenaEnvBuilder
    from isaaclab_arena.environments.arena_env_builder_cfg import ArenaEnvBuilderCfg
    from green_arena.embodiment import GreenChallengeEmbodiment
    from scenes.green_factory import make_scene
    from green_task.observations import LiveGeometry, TOOL_PACKAGES, tensor
    from green_task.contacts import NativeContactEvidence, GeometricHandSeparation
    from green_task.guard import RolloutGuard, ForbiddenWrite
    from green_task.scope import ClosedScopeCertificate, OwnedJointDriver, callable_id
    from green_probe.controller import make_controller, configure_drives

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    def save(name, value):
        (out / name).write_text(json.dumps(value, indent=2, allow_nan=False))
    embodiment = GreenChallengeEmbodiment()
    parameters = configure_drives(embodiment)
    # Authored before physics: diagnostic placement beside the bench, not walking.
    embodiment.scene_config.robot.init_state.pos = (10.26, -.13, .905)
    scene = make_scene(args.cache)
    def configure(cfg):
        cfg.sim.dt, cfg.decimation = .001, 33
        cfg.sim.render_interval = 33
        cfg.episode_length_s = 120.
        return cfg
    arena = IsaacLabArenaEnvironment('green_contact_candidate', scene,
        embodiment=embodiment, env_cfg_callback=configure)
    env = ArenaEnvBuilder(arena, ArenaEnvBuilderCfg(num_envs=2, env_spacing=20.,
        seed=19, solve_relations=False, device=args.device)).make_registered().unwrapped
    env.reset()
    robot, stage = env.scene['robot'], get_current_stage()
    assert not robot.is_fixed_base and robot.num_bodies == 106 and robot.num_joints == 53
    descendants = {'left_hand_base_link', 'right_hand_base_link'}
    while True:
        expanded = descendants | {j.find('child').get('link') for j in embodiment.source.findall('joint') if j.find('parent').get('link') in descendants}
        if expanded == descendants:
            break
        descendants = expanded
    def actors(root, asset):
        mapping = {p.GetName(): str(p.GetPath()) for p in Usd.PrimRange(stage.GetPrimAtPath(root)) if p.HasAPI(UsdPhysics.RigidBodyAPI)}
        assert set(mapping) == set(asset.body_names)
        return mapping
    hands, tools = {}, {}
    for i in range(2):
        prefix = f'/World/envs/env_{i}/'
        mapping = actors(prefix + 'Robot', robot)
        assert descendants <= set(mapping)
        hands[i] = {mapping[n] for n in descendants}
        tools[i] = {p: set(actors(prefix + n, env.scene[n]).values()) for n, p in TOOL_PACKAGES.items()}
    roots = {'robot': '/World/envs/env_0/Robot', **{n: '/World/envs/env_0/' + n for n in TOOL_PACKAGES}}
    geometry = LiveGeometry(env, stage, roots, packages={'robot': 'hands', **TOOL_PACKAGES}, selected_bodies={'robot': descendants})
    ledger = (out / 'substeps.jsonl').open('w')
    class LoggedContacts(NativeContactEvidence):
        def _contacts(self, headers, data, anchors):
            super()._contacts(headers, data, anchors)
            ledger.write(json.dumps(dict(kind='events', step=env.common_step_counter,
                events=[dict(actor0=str(self.decode(h.actor0)), actor1=str(self.decode(h.actor1)), type=int(h.type)) for h in headers])) + '\n')
        def _substep(self, dt):
            super()._substep(dt)
            ledger.write(json.dumps(dict(kind='substep', step=env.common_step_counter,
                substep=self.window.substeps, active=[sorted(p) for p in self.window.active])) + '\n')
    probe = LoggedContacts(env, stage, hands, tools)
    guard = RolloutGuard(env, native_probe=probe)
    probe.separator = GeometricHandSeparation(geometry)
    term = env.action_manager.get_term('joints')
    bounds = tensor(robot.data.joint_pos_limits)[0, term._joint_ids]
    initial = tensor(robot.data.joint_pos)[0, term._joint_ids].clone()
    names = [robot.joint_names[i] for i in term._joint_ids]
    port = make_controller(names, bounds[:, 0], bounds[:, 1], initial)
    sources = {}
    import green_task.scope, green_task.contacts, green_task.guard, green_task.observations
    import green_arena.embodiment, green_arena.inputs, scenes.green_factory, green_probe.controller
    for module in (green_task.scope, green_task.contacts, green_task.guard, green_task.observations,
                   green_arena.embodiment, green_arena.inputs, scenes.green_factory, green_probe.controller):
        path = Path(module.__file__).resolve()
        sources[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    sources[str(Path(__file__).resolve())] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    inventory = ClosedScopeCertificate.inventory(SimpleNamespace(env=env, stage=stage, guard=guard, port=port, probe=probe))
    manifest = dict(schema=1, trust='pinned_vendor_solver_and_immutable_files',
        contact_reporting_reviewed=True, independent_review=False, status='EXPLICIT_CANDIDATE_SELF_AUDIT_ONLY',
        source_sha256=sources, inventory=inventory,
        owned_callbacks=[callable_id(LoggedContacts._contacts), callable_id(LoggedContacts._substep)],
        unsupported=['arbitrary Python/C++ plugins', 'new native handles outside owned guard'],
        contact_review_note='Legacy schema marker records builder self-audit only; independent QA outstanding')
    save('candidate.json', manifest)
    certificate = ClosedScopeCertificate(manifest, env, stage, guard, port, probe)
    probe.certificate = certificate
    driver = OwnedJointDriver(env, port, certificate)
    save('parameters.json', dict(seed=19, dt=.001, decimation=33, solver=[32, 4],
        drives_effort_speed_kp_kd=parameters, setup='prephysics placement beside bench; no task success',
        initial_root=tensor(robot.data.root_link_pose_w).tolist(), joint_names=names,
        initial_joints=initial.tolist(), native_maps=inventory['native_maps']))
    rows = []
    try:
        for step in range(95):
            # Linear interpolation between bounded frozen targets, exclusively joint actuation.
            phase = min(step / 20., 1.) if step < 35 else min((step - 35) / 20., 1.)
            observation = [1-phase, phase, 0.] if step < 35 else [0., 1-phase, phase]
            driver.step(torch.tensor([observation] * 2, device=env.device))
            evidence = guard(env)
            pose, velocity = tensor(robot.data.body_link_pose_w), tensor(robot.data.body_lin_vel_w)
            finite = bool(torch.isfinite(pose).all() and torch.isfinite(velocity).all())
            upright = (tensor(robot.data.root_pos_w)[:, 2] > .55) & (tensor(robot.data.projected_gravity_b)[:, 2] < -.6)
            sample = geometry.sample()
            row = dict(step=step, time=(step+1)*env.step_dt, root=tensor(robot.data.root_link_pose_w).tolist(),
                upright=upright.tolist(), finite=finite, evidence=evidence,
                contacts=probe.last_diagnostics, geometry=sample, violations=guard.violations,
                joints=tensor(robot.data.joint_pos).tolist())
            rows.append(json.loads(json.dumps(row)))
            save('steps.json', rows)
            print('PROBE_STEP', step, finite, upright.tolist(), [d['hand_tool_contact'] for d in probe.last_diagnostics], flush=True)
            if not finite or not upright.all():
                raise AssertionError('Nonfinite/fallen body; preserve failed physical run')
        # Same-tick reads cannot earn dwell: this probe has no task-success counter.
        before = tensor(robot.data.root_link_pose_w)[1].clone()
        env._reset_idx(torch.tensor([0], device=env.device))
        guard.reset([0])
        assert torch.equal(tensor(robot.data.root_link_pose_w)[1], before)
        injected = []
        for asset in (robot, env.scene['rubber_mallet']):
            try:
                asset.root_view.set_root_transforms(asset.root_view.get_root_transforms(), indices=torch.tensor([0], device=env.device))
            except ForbiddenWrite:
                injected.append('native_write_denied')
            else:
                raise AssertionError('Native write escaped')
        UsdPhysics.FixedJoint.Define(stage, '/World/envs/env_0/injected_attachment')
        assert guard.violations[0]
        assert not certificate.valid(env)
        stage.RemovePrim('/World/envs/env_0/injected_attachment')
        old = env.cfg.events.reset.func
        env.cfg.events.reset.func = lambda: None
        assert not certificate.valid(env), 'Unknown configured callback escaped inventory'
        save('injections.json', dict(denied=injected, attachment_invalidated=True,
            unknown_callback_invalidated=not certificate.valid(env), previous_reset=str(old)))
    finally:
        save('result.json', dict(kind='candidate_diagnostic_only', steps=len(rows),
            independent_review=False, full_task_success=False, errors=certificate.errors))
        ledger.close()
        probe.close()
        guard.close()
        env.close()
