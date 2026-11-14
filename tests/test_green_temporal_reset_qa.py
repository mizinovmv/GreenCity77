"""Synthetic Arena temporal-state regression; not a physics or task-success proof."""
from copy import deepcopy
from types import SimpleNamespace
import unittest


class TemporalIsolationTests(unittest.TestCase):
    def test_selected_reset_preserves_positive_neighbor_dwell_and_report_reads(self):
        import torch
        from green_task.task import CollectionRuntime
        from green_task.observations import TOOL_PACKAGES
        class Scene(dict):
            env_origins = torch.zeros((2, 3))
        data = SimpleNamespace(root_link_pose_w=torch.tensor([[0., 0., 1., 0., 0., 0., 1.]] * 2),
                               projected_gravity_b=torch.tensor([[0., 0., -1.]] * 2))
        env = SimpleNamespace(num_envs=2, device='cpu', step_dt=.033, progress_tracker=None,
            episode_length_buf=torch.zeros(2, dtype=torch.long), scene=Scene(robot=SimpleNamespace(data=data)))
        tool = dict(min_C=[-.1, -.1, .01], max_C=[.1, .1, .1],
                    linear_velocity_W=[0., 0., 0.], angular_velocity_W=[0., 0., 0.])
        tools = {p: [deepcopy(tool), deepcopy(tool)] for p in TOOL_PACKAGES.values()}
        evidence = [dict(forbidden_motion=False, released=dict.fromkeys(TOOL_PACKAGES.values(), True)) for _ in range(2)]
        runtime = CollectionRuntime(env, SimpleNamespace(sample=lambda: deepcopy(tools)), evidence=lambda _: evidence)
        data.root_link_pose_w[:, 0] = 10.  # Synthetic input fixture, never a physical rollout.
        for step in range(10):
            env.episode_length_buf[:] = step
            runtime.step()
        before = deepcopy(runtime.report()[1])
        self.assertGreater(before['temporal'][0]['consecutive_steps'], 0)
        self.assertFalse(before['success'])
        for _ in range(20):
            self.assertEqual(runtime.report()[1], before)
        runtime.reset([0])
        self.assertEqual(runtime.report()[1], before)
        self.assertEqual(runtime.report()[0]['temporal'][0]['consecutive_steps'], 0)
        env.episode_length_buf[0] = 0
        env.episode_length_buf[1] += 1
        report = runtime.step()
        self.assertEqual(report[1]['temporal'][0]['consecutive_steps'], before['temporal'][0]['consecutive_steps'] + 1)
        for _ in range(20):
            self.assertEqual(runtime.report(), report)
