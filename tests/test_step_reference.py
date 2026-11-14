import unittest
from green_locomotion.step_reference import reference


class StepReferenceTests(unittest.TestCase):
    def test_starts_at_standing_and_does_not_drive_upper_body(self):
        self.assertTrue(all(v == 0 for v in reference(0.).values()))
        self.assertTrue(all(any(part in name for part in ('hip', 'knee', 'ankle'))
                            for name in reference(10.)))

    def test_bounded_smooth_reference_and_alternating_knee_lift(self):
        previous = reference(0.)
        for index in range(1, 1201):
            current = reference(index * .01)
            self.assertLessEqual(max(abs(v) for v in current.values()), .81)
            self.assertLess(max(abs(current[n] - previous[n]) for n in current), .03)
            previous = current
        a, b = reference(4.5), reference(5.5)
        self.assertGreater(a['left_knee_pitch_joint'], a['right_knee_pitch_joint'])
        self.assertGreater(b['right_knee_pitch_joint'], b['left_knee_pitch_joint'])

    def test_slow_support_transfer_preserves_alternating_bounded_leg_targets(self):
        left, right = reference(5., stride=0., slow_transfer=True), reference(7., stride=0., slow_transfer=True)
        self.assertGreater(left['left_knee_pitch_joint'], left['right_knee_pitch_joint'])
        self.assertGreater(right['right_knee_pitch_joint'], right['left_knee_pitch_joint'])
        self.assertAlmostEqual(left['left_hip_roll_joint'], .24)
        self.assertAlmostEqual(right['right_hip_roll_joint'], -.24)
        self.assertLessEqual(max(abs(v) for v in left.values()), .81)
