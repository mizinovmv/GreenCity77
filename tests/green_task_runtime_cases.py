"""After AppLauncher: reference equivalence uses replay, never policy evidence."""
from types import SimpleNamespace
import torch
from green_task.task import CollectionRuntime
from green_task.observations import TOOL_PACKAGES, INTERIOR
from green_factory.episode import EpisodeMonitor, Observation, ToolObservation


def replay_cases():
    import copy
    from green_task.native import GreenCollectionTask
    task = GreenCollectionTask()
    criterion = task.get_termination_cfg().success[0]
    cfg = SimpleNamespace(sim=SimpleNamespace(dt=.001), decimation=33,
                          task_progress=SimpleNamespace(success_criteria=[criterion]))
    copied = copy.deepcopy(task)
    task.configure(cfg)
    assert copied.configured_dt is None  # Isaac Lab callbacks own separate deep copies.
    assert cfg.task_progress.success_criteria[0].canonical_predicate_sequences['default_sequence'][1][0].required_steps == 16
    cfg.sim.dt, cfg.decimation = .001, 20
    task.configure(cfg)
    assert cfg.task_progress.success_criteria[0].canonical_predicate_sequences['default_sequence'][1][0].required_steps == 25
    packages = list(TOOL_PACKAGES.values())
    tool = dict(min_C=[-.1, -.1, .01], max_C=[.1, .1, .1],
                linear_velocity_W=[0., 0., 0.], angular_velocity_W=[0., 0., 0.])
    data = SimpleNamespace(root_link_pose_w=torch.tensor([[0., 0., 1., 1., 0., 0., 0.]] * 2),
                           projected_gravity_b=torch.tensor([[0., 0., -1.]] * 2))
    env = SimpleNamespace(num_envs=2, device='cpu', step_dt=.033,
        episode_length_buf=torch.zeros(2, dtype=torch.long),
        scene={'robot': SimpleNamespace(data=data)}, progress_tracker=None)
    class Scene(dict):
        env_origins = torch.zeros((2, 3))
    env.scene = Scene(env.scene)
    tools = {p: [dict(tool), dict(tool)] for p in packages}
    evidence = [dict(forbidden_motion=False, released={p: True for p in packages}) for _ in range(2)]
    runtime = CollectionRuntime(env, SimpleNamespace(sample=lambda: tools), evidence=lambda _: evidence)
    oracle = EpisodeMonitor(crate_min_C=INTERIOR[0], crate_max_C=INTERIOR[1],
                            dwell_s=.5, linear_limit=.05, angular_limit=.1)
    for i in range(2):
        oracle.reset(i, (0., 0.))
    for step in range(22):
        env.episode_length_buf[:] = step
        data.root_link_pose_w[0, 0] = 10.
        if step == 18:  # lose one tool after current success; no latch
            tools[packages[0]][0] = dict(tool, max_C=[1., .1, .1])
        report = runtime.step()
        for i in range(2):
            observed = {p: ToolObservation(**tools[p][i], released=True) for p in packages}
            expected = oracle.update(i, Observation(tuple(data.root_link_pose_w[i, :2].tolist()),
                                    False, False, .033, observed))
            assert report[i]['phase'] == expected.phase
            assert report[i]['success'] == expected.success
            assert report[i]['temporal'][0]['consecutive_steps'] == expected.consecutive_steps
    assert report[0]['success'] is False and report[1]['phase'] == 'walk'
    preserved = runtime.report()[1]
    runtime.reset([0])
    assert runtime.report()[1] == preserved
    evidence[0] = {}  # no absence-of-teleport inference from bounded movement
    env.episode_length_buf += 1
    assert runtime.step()[0]['reason'] == 'invalid_or_missing_evidence'
    try:
        runtime.step()
    except RuntimeError:
        pass
    else:
        raise AssertionError('Duplicate callback accepted')
    assert all(row['phase'] == 'failed' for row in runtime.report())
    evidence[0] = dict(forbidden_motion=False, released={p: True for p in packages})
    tools[packages[0]][0] = dict(tool, angular_velocity_W=[float('nan'), 0., 0.])
    isolated = CollectionRuntime(env, SimpleNamespace(sample=lambda: tools), evidence=lambda _: evidence)
    checked = isolated.step()
    assert checked[0]['phase'] == 'failed' and checked[1]['phase'] == 'walk'
    print('REPLAY_ORACLE_TEMPORAL_RESET_ISOLATION_PASS (not physics/policy success)', flush=True)


def live_negative(env, geometry):
    runtime = CollectionRuntime(env, geometry)  # intentionally no verified guard
    action = torch.zeros((env.num_envs, env.action_manager.total_action_dim), device=env.device)
    env.step(action)  # passive negative diagnostic only
    rows = runtime.step()
    assert all(r['phase'] == 'failed' and not r['success'] for r in rows)
    assert all(r['reason'] == 'invalid_or_missing_evidence' for r in rows)
    before = runtime.report()[1]
    env._reset_idx(torch.tensor([0], device=env.device))
    runtime.reset([0])
    assert runtime.report()[1] == before
    print('LIVE_MISSING_GUARD_REJECTED_RESET_ISOLATION', rows, flush=True)
    return rows
