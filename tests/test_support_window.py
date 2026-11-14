"""Physical support requires a full dwell and upward force in every environment."""
import math
import unittest
from scenes.settling import support_window_pass


class SupportWindowTests(unittest.TestCase):
    def test_every_environment_has_upward_support(self):
        self.assertTrue(support_window_pass([9.8, 10.1], 9.81, 2000, .0005))

    def test_negative_or_insufficient_force_in_one_environment_rejects_batch(self):
        self.assertFalse(support_window_pass([9.8, -9.8], 9.81, 2000, .0005))
        self.assertFalse(support_window_pass([9.8, .98], 9.81, 2000, .0005))
        self.assertFalse(support_window_pass([1.], 10., 2000, .0005))

    def test_final_frame_cannot_replace_complete_support_window(self):
        self.assertFalse(support_window_pass([9.8], 9.81, 1, .0005))
        self.assertFalse(support_window_pass([9.8], 9.81, 1999, .0005))

    def test_missing_or_nonfinite_support_is_not_evidence(self):
        for force, weight in [([], 9.81), ([math.nan], 9.81), ([math.inf], 9.81), ([9.81], 0), ([9.81], math.nan)]:
            with self.subTest(force=force, weight=weight):
                self.assertFalse(support_window_pass(force, weight, 2000, .0005))
