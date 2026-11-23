import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

from green_train import metrics, monitor

HAS_TORCH = importlib.util.find_spec('torch') is not None


def sums(**values):
    base = dict.fromkeys(metrics.FIELDS, 0.)
    base.update(values)
    return base


class EpisodeTest(unittest.TestCase):
    def test_ratios_use_only_commanded_steps(self):
        episode = metrics.episode_metrics(sums(steps=100, lin_ratio=45., lin_count=50, moving=50, double_support=10,
                                               clearance=1.6, swing=20, saturated=2, peak_power=1800.), fallen=False)
        self.assertAlmostEqual(episode['lin_ratio'], .9)
        self.assertAlmostEqual(episode['double_support'], .2)
        self.assertAlmostEqual(episode['clearance'], .08)
        self.assertAlmostEqual(episode['saturated'], .02)
        self.assertEqual(episode['peak_power'], 1800.)
        self.assertEqual(episode['fall_rate'], 0.)
        self.assertNotIn('yaw_ratio', episode)

    def test_first_episodes_are_a_plain_mean(self):
        summary = {}
        for count, value in enumerate((1., 0., 0., 1.), 1):
            metrics.smooth(summary, {'fall_rate': value}, count)
        self.assertAlmostEqual(summary['fall_rate'], .5)


class ReadinessTest(unittest.TestCase):
    def find(self, checks, skill, metric, op=None):
        return next(c for c in checks if c['skill'] == skill and c['metric'] == metric and (op is None or c['op'] == op))

    def test_pass_fail_and_pending(self):
        summary = {name: {'fall_rate': 0., 'saturated': 0., 'peak_power': 900.} for name in ('walk', 'steps')}
        summary['walk'].update(lin_ratio=1.3, double_support=.2, clearance=.09)
        summary['steps'].update(fall_rate=.1, step_height=.16)
        checks = metrics.readiness(summary, {'walk': 50, 'steps': 50})
        self.assertEqual(self.find(checks, 'walk', 'lin_ratio', '>=')['status'], 'pass')
        self.assertEqual(self.find(checks, 'walk', 'lin_ratio', '<=')['status'], 'fail')
        self.assertEqual(self.find(checks, 'steps', 'fall_rate')['status'], 'fail')
        self.assertEqual(self.find(checks, 'steps', 'step_height')['status'], 'pass')
        self.assertEqual(self.find(checks, 'squat', 'height_error')['status'], 'pending')

    def test_too_few_episodes_are_pending(self):
        checks = metrics.readiness({'walk': {'fall_rate': 0.}}, {'walk': 3})
        self.assertEqual(self.find(checks, 'walk', 'fall_rate')['status'], 'pending')

    def test_acceptance_limits_of_issue_94_are_checked(self):
        targets = {(metric, threshold) for metric, _, threshold, _, _ in metrics.CITY_TARGETS}
        self.assertIn(('saturated', .01), targets)
        self.assertIn(('peak_power', 2400.), targets)
        self.assertIn(('step_height', .15), targets)


class MonitorTest(unittest.TestCase):
    def test_states_from_launcher_files(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            self.assertEqual(monitor.run_state(root)['status'], 'not started')
            (path / 'pid').write_text(str(os.getpid()))
            (path / 'train.log').write_text('Learning iteration 3/40\nLearning iteration 17/40\n')
            state = monitor.run_state(root)
            self.assertEqual((state['status'], state['iteration'], state['iterations']), ('running', 17, 40))
            (path / 'exit.status').write_text('1\n')
            self.assertEqual(monitor.run_state(root)['status'], 'failed (1)')

    def test_dead_process_without_exit_is_not_success(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / 'pid').write_text('999999999')
            self.assertEqual(monitor.run_state(root)['status'], 'stopped without exit.status')

    def test_report_lists_failed_checks(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / 'model').mkdir()
            checks = metrics.readiness({'walk': {'fall_rate': .2}}, {'walk': 50})
            report = {'updated_unix': 0., 'episodes': {'walk': 50}, 'checks': checks, 'total': len(checks),
                      'ready': sum(c['status'] == 'pass' for c in checks)}
            (Path(root) / 'model' / 'metrics.json').write_text(json.dumps(report))
            (Path(root) / 'exit.status').write_text('0')
            text = monitor.render(monitor.run_state(root), monitor.load_metrics(root))
            self.assertIn('finished', text)
            self.assertIn('walk fall_rate', text)
            self.assertEqual(monitor.main([root, '--json']), 0)


@unittest.skipUnless(HAS_TORCH, 'needs torch from the mlrig runtime')
class TorchMetricsTest(unittest.TestCase):
    def state(self, torch, **overrides):
        s = dict(command_xy=torch.tensor([[.5, 0.], [0., 0.]]), velocity_xy=torch.tensor([[.4, .1], [.0, .0]]),
                 command_yaw=torch.tensor([0., 1.]), yaw_rate=torch.tensor([0., .9]),
                 contact_time=torch.tensor([[.2, 0.], [.5, .5]]), foot_clearance=torch.tensor([[0., .06], [0., 0.]]),
                 torque=torch.tensor([[10., 10.], [0., 0.]]), joint_velocity=torch.tensor([[5., -5.], [0., 0.]]),
                 torque_ratio=torch.tensor([[.5, .995], [.1, .1]]), height=torch.tensor([.9, .8]),
                 target_height=torch.tensor([.9, .75]), gravity_xy=torch.zeros(2, 2), target_gravity_xy=torch.zeros(2, 2),
                 upper_joints=torch.zeros(2, 3), upper_targets=torch.zeros(2, 3), foot_slip=torch.zeros(2))
        s.update(overrides)
        return s

    def test_per_step_row(self):
        import torch
        rows = metrics.per_step(torch, self.state(torch))
        row = dict(zip(metrics.FIELDS, rows[0].tolist()))
        self.assertAlmostEqual(row['lin_ratio'], .8, places=5)
        self.assertEqual((row['lin_count'], row['swing'], row['double_support'], row['saturated']), (1., 1., 0., 1.))
        self.assertAlmostEqual(row['clearance'], .06, places=6)
        self.assertAlmostEqual(row['peak_power'], 50., places=4)
        standing = dict(zip(metrics.FIELDS, rows[1].tolist()))
        self.assertEqual((standing['lin_count'], standing['moving'], standing['swing']), (0., 0., 0.))
        self.assertAlmostEqual(standing['yaw_ratio'], .9, places=5)
        self.assertAlmostEqual(standing['height_error'], .05, places=5)

    def test_clearance_counts_a_curb_edge_under_the_foot(self):
        import torch
        hits = torch.tensor([[[0., 0., 0.], [.1, 0., .15], [1., 0., .15]]])
        feet = torch.tensor([[[0., 0., .067 + .2], [1., 0., .067 + .16]]])
        clearance = metrics.foot_clearance(torch, feet, hits)
        self.assertAlmostEqual(clearance[0, 0].item(), .05, places=5)
        self.assertAlmostEqual(clearance[0, 1].item(), .01, places=5)

    def test_skill_summary_keeps_episodes_apart(self):
        import numpy as np
        import torch
        tracker = metrics.SkillMetrics(('walk', 'steps'), 2, 'cpu')
        rows = torch.zeros(2, len(metrics.FIELDS))
        rows[:, metrics.FIELDS.index('steps')] = 1.
        rows[0, metrics.FIELDS.index('peak_power')] = 300.
        rows[1, metrics.FIELDS.index('peak_power')] = 100.
        tracker.update(rows)
        rows[0, metrics.FIELDS.index('peak_power')] = 200.
        tracker.update(rows)
        tracker.finish(np.array([0, 1]), np.array([0, 1]), np.array([False, True]), np.array([.1, .12]))
        self.assertEqual(tracker.summary['walk']['peak_power'], 300.)
        self.assertEqual(tracker.summary['steps']['fall_rate'], 1.)
        self.assertNotIn('step_height', tracker.summary['steps'])
        self.assertNotIn('peak_power', tracker.summary['steps'])
        self.assertEqual(float(tracker.sums.abs().sum()), 0.)

    def test_swing_and_anchor_rewards(self):
        import torch
        from green_train import rewards
        deficit = rewards.swing_deficit(torch, torch.tensor([[0., .04]]), torch.tensor([[.3, 0.]]), torch.tensor([[.5, 0.]]))
        self.assertAlmostEqual(deficit.item(), .06 ** 2, places=6)
        still = rewards.swing_deficit(torch, torch.tensor([[0., .04]]), torch.tensor([[.3, 0.]]), torch.tensor([[0., 0.]]))
        self.assertEqual(still.item(), 0.)
        weight = torch.tensor([[0., 1.]])
        value = rewards.anchored_deviation(torch, torch.tensor([[5., 1.]]), torch.zeros(1, 2), weight)
        self.assertAlmostEqual(value.item(), 1.)


if __name__ == '__main__':
    unittest.main()
