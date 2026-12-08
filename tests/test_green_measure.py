import math
import unittest

import numpy as np

from green_diagnostic.measure import JointMeter, rpm_limits, stats


class GreenMeasureTests(unittest.TestCase):
    def test_rpm_profile_converts_only_speed_limits(self):
        row = rpm_limits({'actuator_velocity_limit': 130., 'joint_velocity_limit': 130., 'joint_effort_limit': 380.})
        self.assertAlmostEqual(row['joint_velocity_limit'], 130 * 2 * math.pi / 60)
        self.assertAlmostEqual(row['actuator_velocity_limit'], 13.6135, places=3)
        self.assertEqual(row['joint_effort_limit'], 380.)

    def test_power_energy_and_saturation_match_torque_times_speed(self):
        meter = JointMeter(['a', 'b'], [10., 5.], [4., 2.], .001)
        meter.update(np.array([2., -2.]), np.array([10., 3.]))
        meter.update(np.array([-1., 1.]), np.array([4., -5.]))
        joints = meter.joints()
        self.assertEqual(joints['a']['peak_power_w'], 20.)
        self.assertEqual(joints['b']['peak_power_w'], 6.)
        self.assertEqual(joints['a']['torque_saturation_fraction'], .5)
        self.assertEqual(joints['b']['speed_saturation_fraction'], .5)
        self.assertAlmostEqual(joints['a']['rms_torque_nm'], math.sqrt((100 + 16) / 2))
        self.assertAlmostEqual(meter.positive_energy.sum(), .02)
        self.assertEqual(meter.total_power, [20., 0.])
        self.assertEqual(meter.summary(weight=100., distance=1.)['any_joint_torque_saturation_fraction'], 1.)

    def test_summary_keeps_short_distance_cost_undefined(self):
        meter = JointMeter(['a'], [10.], [4.], .001)
        meter.update(np.array([1.]), np.array([48.]))
        summary = meter.summary(weight=100., distance=.05)
        self.assertIsNone(summary['cost_of_transport'])
        self.assertEqual(summary['bus_current_lower_bound_a']['peak'], 1.)

    def test_stats_report_percentiles_and_peak(self):
        self.assertEqual(stats(range(101)), {'p50': 50., 'p95': 95., 'p99': 99., 'max': 100.})
