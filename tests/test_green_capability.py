import unittest

from green_diagnostic.capability import catalog, ramp, verdict


class GreenCapabilityTests(unittest.TestCase):
    def test_catalog_covers_every_group(self):
        cases = catalog()
        groups = [case['group'] for case in cases.values()]
        self.assertEqual(len(cases), 99)
        self.assertEqual({name: groups.count(name) for name in set(groups)},
                         {'locomotion': 15, 'upper_body': 40, 'hands': 2, 'posture': 15, 'payload': 10, 'push': 12, 'step': 5})

    def test_ramp_rises_holds_and_returns(self):
        self.assertEqual([ramp(t, 350) for t in (-1, 0, 75, 224, 300)], [0., 0., 1., 1., 0.])
        self.assertAlmostEqual(ramp(262, 350), .5067, places=3)

    def test_verdict_separates_failure_warning_and_pass(self):
        self.assertEqual(verdict(True, True, 1., .1, .1, 0., .1, 10.), ('FAIL', ['fall']))
        self.assertEqual(verdict(False, False, 1., .1, .1, 0., .1, 10.), ('FAIL', ['not_completed']))
        self.assertEqual(verdict(True, False, 1., .1, .1, 0., .1, 10.), ('PASS', []))
        self.assertEqual(verdict(True, False, .5, .9, .9, .01, .5, 3000.),
                         ('WARN', ['tracking', 'torque', 'speed', 'torque_speed_envelope', 'thermal', 'bus_power']))
