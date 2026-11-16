"""Diagnostic horizons cannot silently modify training or hide first failures."""
import unittest
from types import SimpleNamespace


class StandDiagnosticTests(unittest.TestCase):
    def options(self, **changes):
        return SimpleNamespace(**dict(dict(diagnostic_stand_seconds=20., mode='characterize',
            matched_evaluation=True, support_critic=True, migrate_support_critic=False,
            num_envs=8, stage='stand', seed=20261116, checkpoint='parent.pt'), **changes))

    def test_horizon_extension_is_explicit_frozen_training_seed_only(self):
        from green_wheels.stand_diagnostic import diagnostic_horizon
        self.assertEqual(diagnostic_horizon(self.options()), 20.)
        self.assertEqual(diagnostic_horizon(self.options(diagnostic_stand_seconds=None)), 5.)
        for change in ({'mode':'train'}, {'num_envs':64}, {'stage':'translate'},
                       {'seed':17029}, {'support_critic':False}, {'matched_evaluation':False},
                       {'migrate_support_critic':True}, {'checkpoint':None}):
            with self.assertRaises(ValueError):
                diagnostic_horizon(self.options(**change))
