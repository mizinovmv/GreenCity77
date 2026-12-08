import unittest

import numpy as np

from green_diagnostic.capability import catalog, curb_foot_contacts, extended_catalog, ramp, verdict


class GreenCapabilityTests(unittest.TestCase):
    def test_catalog_covers_every_group(self):
        cases = catalog()
        groups = [case['group'] for case in cases.values()]
        self.assertEqual(len(cases), 99)
        self.assertEqual({name: groups.count(name) for name in set(groups)},
                         {'locomotion': 15, 'upper_body': 40, 'hands': 2, 'posture': 15, 'payload': 10, 'push': 12, 'step': 5})

    def test_extended_catalog_covers_arm_loads_and_push_phases(self):
        cases = extended_catalog()
        groups = [case['group'] for case in cases.values()]
        self.assertEqual((groups.count('arm_payload'), groups.count('push_phase')), (8, 96))
        self.assertEqual({case['push_at'] for case in cases.values() if case['group'] == 'push_phase'}, {150 + 5 * n for n in range(8)})
        self.assertFalse(set(cases) & set(catalog()))

    def test_ramp_rises_holds_and_returns(self):
        self.assertEqual([ramp(t, 350) for t in (-1, 0, 75, 224, 300)], [0., 0., 1., 1., 0.])
        self.assertAlmostEqual(ramp(262, 350), .5067, places=3)

    def test_curb_support_requires_height_width_and_load(self):
        positions = np.array([[2., .1, .145], [2., -.1, .045]])
        loads = np.array([120., 120.])
        self.assertEqual(curb_foot_contacts(positions, loads, .1, 1.65, 3.85).tolist(), [True, False])
        positions[1, 2] = .145
        self.assertEqual(curb_foot_contacts(positions, np.array([120., 0.]), .1, 1.65, 3.85).tolist(), [True, False])
        positions[0, 1] = 5.
        positions[1, 0] = 4.2
        self.assertEqual(curb_foot_contacts(positions, loads, .1, 1.65, 3.85).tolist(), [False, False])

    def test_verdict_separates_failure_warning_and_pass(self):
        self.assertEqual(verdict(True, True, 1., .1, .1, 0., .1, 10.), ('FAIL', ['fall']))
        self.assertEqual(verdict(False, False, 1., .1, .1, 0., .1, 10.), ('FAIL', ['not_completed']))
        self.assertEqual(verdict(True, False, 1., .1, .1, 0., .1, 10.), ('PASS', []))
        self.assertEqual(verdict(True, False, .5, .9, .9, .01, .5, 3000.),
                         ('WARN', ['tracking', 'torque', 'speed', 'torque_speed_envelope', 'thermal', 'bus_power']))
