"""Fresh velocity learning admission and predeclared regression stop."""
import unittest
from types import SimpleNamespace


class VelocityLearningTests(unittest.TestCase):
    def args(self, **changes):
        values = dict(wheel_control='velocity-v1', mode='train', actor_transfer=False,
                      safe_terminal=True, balance_objective='legacy', entropy_coef=0.,
                      stage='stand', checkpoint=None, seed=20261116)
        return SimpleNamespace(**dict(values, **changes))

    def test_fresh_velocity_lineage_explicitly_admits_entropy_zero_without_parent(self):
        from green_wheels.train import velocity_initialization
        protocol = velocity_initialization(self.args())
        self.assertEqual(protocol['seed'], 20261116)
        self.assertIsNone(protocol['parent_checkpoint_sha256'])
        self.assertEqual(protocol['initialization'], 'fresh actor/critic/Adam; no torque transfer')
        self.assertIsNone(velocity_initialization(self.args(checkpoint='retained.pt')))
        self.assertIsNone(velocity_initialization(self.args(wheel_control='torque')))
        for change in ({'safe_terminal': False}, {'balance_objective':'lateral-v1'},
                       {'actor_transfer':True}, {'stage':'translate'}, {'entropy_coef':.005}):
            with self.assertRaises(ValueError):
                velocity_initialization(self.args(**change))

    def test_midpoint_window_regresses_only_below_half_baseline(self):
        from green_wheels.train import duration_regression
        baseline = [1., 1.2, 1.4]
        self.assertTrue(duration_regression(baseline, [.2, .4, .5]))
        self.assertFalse(duration_regression(baseline, [.6, .7, .8]))
        self.assertFalse(duration_regression(baseline, []))

    def test_large_collectors_require_compatible_resume_and_cannot_expand_frozen_eval(self):
        from green_wheels.train import validate_collector
        for count in (128, 256):
            args = self.args(num_envs=count, iterations=2, matched_evaluation=True, checkpoint='parent.pt')
            validate_collector(args)
            for changes in ({'mode':'characterize'}, {'checkpoint':None}, {'safe_terminal':False},
                            {'matched_evaluation':False}, {'wheel_control':'torque'}, {'stage':'turn'}):
                with self.assertRaises(ValueError):
                    validate_collector(SimpleNamespace(**dict(vars(args), **changes)))
        with self.assertRaises(ValueError):
            validate_collector(self.args(num_envs=4096, matched_evaluation=True, checkpoint='parent.pt'))
