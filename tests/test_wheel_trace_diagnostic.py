"""Offline evidence must preserve per-environment event order, not infer a cause."""
import unittest

from green_wheels.trace_diagnostic import analyze


class TraceDiagnosticTests(unittest.TestCase):
    def test_overspeed_context_keeps_neighbor_reset_separate(self):
        rows = [dict(control=i, phase='train', age=age, fall=fall,
                     dq=[[speed], [0.]], q=[[0.], [0.]])
                for i, age, fall, speed in [(0, [20, 40], [False, True], 1.),
                    (1, [21, 1], [False, False], 9.), (2, [22, 2], [True, False], 1.)]]
        report = analyze(rows, {'joint_names': ['ankle'], 'mimics': []}, [6.])
        event = report['speed_events'][0]
        self.assertEqual((event['env'], event['joint'], event['control']), (0, 'ankle', 1))
        self.assertEqual(event['sample']['age'], 21)
        self.assertFalse(event['sample']['fall'])
        self.assertTrue(event['after']['fall'])
        self.assertEqual(report['age_restarts'], [{'env': 1, 'control': 1, 'previous_age': 40, 'age': 1}])
        self.assertFalse(report['substep_order_available'])

    def test_mimic_error_uses_signed_gearing_and_reports_actual_env(self):
        rows = [dict(control=7, phase='train', age=[8, 8], fall=[False, False],
                     q=[[.2, -.3], [.2, -.1]], dq=[[0., 0.], [0., 0.]])]
        report = analyze(rows, {'joint_names': ['leader', 'follower'],
                               'mimics': [[1, 0, -2., .1]]}, [6., 6.])
        peak = report['mimic_peak']
        self.assertEqual((peak['env'], peak['control'], peak['follower']), (1, 7, 'follower'))
        self.assertAlmostEqual(peak['error_rad'], .2)

    def test_corrupt_or_incomplete_evidence_is_rejected(self):
        valid = dict(control=0, phase='train', age=[1], fall=[False], q=[[0.]], dq=[[0.]])
        mapping = {'joint_names': ['ankle'], 'mimics': []}
        for changes in ({'dq': [[float('nan')]]}, {'q': [[]]}, {'age': []},
                        {'contact_force': [[[float('inf'), 0., 0.]]]}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                analyze([dict(valid, **changes)], mapping, [6.])
        with self.assertRaises(ValueError):
            analyze([valid, valid], mapping, [6.])

    def test_missing_after_sample_stays_unknown(self):
        row = dict(control=12, phase='train', age=[3], fall=[False], q=[[0.]], dq=[[-7.]])
        report = analyze([row], {'joint_names': ['ankle'], 'mimics': []}, [6.])
        self.assertIsNone(report['speed_events'][0]['before'])
        self.assertIsNone(report['speed_events'][0]['after'])
        self.assertEqual(report['final_samples'][0]['dq'], [-7.])


if __name__ == '__main__':
    unittest.main()
