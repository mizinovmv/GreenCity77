"""Raw motion scoring never substitutes final-frame values for a full dwell."""
import math
import unittest
from scenes.settling import motion_window_pass


class SettlingWindowTests(unittest.TestCase):
    def test_half_millisecond_window_requires_two_thousand_samples(self):
        self.assertFalse(motion_window_pass([[0, 0]], 1999, .0005))
        self.assertTrue(motion_window_pass([[0, 0]], 2000, .0005))

    def test_transient_violation_in_any_link_rejects_window(self):
        self.assertFalse(motion_window_pass([[.001, .001], [.001, .07]], 2000, .0005))
        self.assertFalse(motion_window_pass([[.011, .001], [0, 0]], 2000, .0005))

    def test_limits_are_strict_and_invalid_or_missing_evidence_fails(self):
        for peaks in [[], [[.01, 0]], [[0, .05]], [[math.nan, 0]], [[0, math.inf]], [[-1, 0]]]:
            with self.subTest(peaks=peaks):
                self.assertFalse(motion_window_pass(peaks, 1000, .001))
        self.assertFalse(motion_window_pass([[0, 0]], 1000, 0))

    def test_valid_every_link_window_passes_at_original_timestep(self):
        self.assertTrue(motion_window_pass([[.009, .049], [0, 0]], 1000, .001))
