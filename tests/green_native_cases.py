"""Real denied writes, transient authoring, physical fall and native reset checks."""
import json
import torch
from pxr import UsdPhysics
from green_task.guard import ForbiddenWrite
from green_task.observations import tensor


def native_negative(env, stage):
    robot, guard = env.scene['robot'], env.green_collection_guard
    actions = torch.zeros((env.num_envs, env.action_manager.total_action_dim), device=env.device)
    results = []
    assert env.progress_tracker is not None and env.green_collection.tracker is None

    def advance(expected):
        _, _, terminated, _, extras = env.step(actions)
        rows = extras['green_collection_terminal']
        assert terminated.tolist() == [True, True], terminated
        assert [row['reason'] for row in rows] == expected, rows
        assert not any(row['success'] for row in rows)
        if hasattr(env, 'green_contact_probe'):
            diagnostics = env.green_contact_probe.last_diagnostics
            assert all(d['substeps'] == env.cfg.decimation and not d['errors'] for d in diagnostics), diagnostics
            print('NATIVE_CONTACT_WINDOW', json.dumps(diagnostics), flush=True)
        results.append(rows)

    advance(['invalid_or_missing_evidence'] * 2)
    for asset in (robot, env.scene['rubber_mallet']):
        before = tensor(asset.data.root_link_pose_w).clone()
        try:
            asset.write_root_pose_to_sim(before[:1].clone(), env_ids=torch.tensor([0], device=env.device))
        except ForbiddenWrite:
            pass
        else:
            raise AssertionError('High-level root/object writer escaped guard')
        assert torch.equal(tensor(asset.data.root_link_pose_w), before), 'Denied write mutated scene'
        advance(['forbidden_motion', 'invalid_or_missing_evidence'])
    try:
        robot.root_view.set_root_transforms(robot.root_view.get_root_transforms(),
                                            indices=torch.tensor([0], device=env.device))
    except ForbiddenWrite:
        pass
    else:
        raise AssertionError('Native root setter escaped guard')
    advance(['forbidden_motion', 'invalid_or_missing_evidence'])
    wrench = env.scene['adjustable_wrench']
    try:
        wrench.root_view.set_dof_actuation_forces(torch.ones((2, wrench.num_joints), device=env.device),
                                                 indices=torch.tensor([0], device=env.device))
    except ForbiddenWrite:
        pass
    else:
        raise AssertionError('Nonzero tool actuation escaped zero-only flush guard')
    advance(['forbidden_motion', 'invalid_or_missing_evidence'])
    # Transient authoring cannot disappear between control samples unnoticed.
    path = '/World/envs/env_0/forbidden_attachment_probe'
    UsdPhysics.FixedJoint.Define(stage, path)
    stage.RemovePrim(path)
    advance(['forbidden_motion', 'invalid_or_missing_evidence'])
    # Diagnostic setup: sideways initial root, then one real physics step.
    # This is an explicitly labelled negative placement, never walking success.
    pose = tensor(robot.data.root_link_pose_w)[:1].clone()
    pose[0, 2:7] = torch.tensor([2., 2 ** -.5, 2 ** -.5, 0., 0.], device=env.device)
    with guard.setup([0]):
        robot.write_root_pose_to_sim(pose, env_ids=torch.tensor([0], device=env.device))
    advance(['fallen', 'invalid_or_missing_evidence'])
    before_root = tensor(robot.data.root_link_pose_w)[1].clone()
    before_last = env.green_collection.last[1].clone()
    env._reset_idx(torch.tensor([0], device=env.device))
    assert torch.equal(tensor(robot.data.root_link_pose_w)[1], before_root)
    assert torch.equal(env.green_collection.last[1], before_last)
    assert not guard.violations[1], 'Reset writes leaked into other env guard'
    # Repeated termination/progress queries in one control tick earn no new dwell.
    events = env.progress_tracker.get_events()
    reset_state = env.green_collection.failed.clone()
    env.termination_manager.compute()
    env.termination_manager.compute()
    assert torch.equal(env.green_collection.failed, reset_state), "Query after reset sampled without a native step"
    env.update_task_progress()
    env.update_task_progress()
    assert env.progress_tracker.get_events() == events
    print('NATIVE_TASK_GUARD_FALL_RESET_PASS', json.dumps(results), flush=True)
    guard.close()
    return results


def contact_guard(env):
    """Diagnostic inventory from the pinned Green URDF descendants/native body names."""
    from pxr import Usd, UsdPhysics
    from isaaclab.sim.utils import get_current_stage
    from green_arena.inputs import load_inputs
    from green_task.contacts import NativeContactEvidence
    from green_task.guard import RolloutGuard
    from green_task.observations import TOOL_PACKAGES
    source, stage = load_inputs(), get_current_stage()
    descendants = {'left_hand_base_link', 'right_hand_base_link'}
    changed = True
    while changed:
        changed = False
        for joint in source.findall('joint'):
            parent, child = joint.find('parent').get('link'), joint.find('child').get('link')
            if parent in descendants and child not in descendants:
                descendants.add(child)
                changed = True
    def actors(root, asset):
        bodies = {p.GetName(): str(p.GetPath()) for p in Usd.PrimRange(stage.GetPrimAtPath(root))
                  if p.HasAPI(UsdPhysics.RigidBodyAPI)}
        assert set(bodies) == set(asset.body_names), 'Native contact actor map mismatch'
        return bodies
    hands, tools = {}, {}
    for i in range(env.num_envs):
        prefix = f'/World/envs/env_{i}/'
        robot = actors(prefix + 'Robot', env.scene['robot'])
        assert descendants <= set(robot), 'Audited hand link absent from native body map'
        hands[i] = {robot[name] for name in descendants}
        tools[i] = {p: set(actors(prefix + name, env.scene[name]).values()) for name, p in TOOL_PACKAGES.items()}
    probe = NativeContactEvidence(env, stage, hands, tools)
    env.green_contact_probe = probe
    return RolloutGuard(env, native_probe=probe)
