import math
import unittest
from green_wheels.motor import Motor, periodic


class MotorTests(unittest.TestCase):
    def test_power_peak_braking_and_invalid_ratings(self):
        motor = Motor()
        self.assertEqual(motor.limit(999., 10.) * 10., 150.)
        self.assertEqual(motor.limit(-999., -10.) * -10., 150.)
        self.assertEqual(motor.limit(-999., 20.), -30.)
        self.assertEqual(motor.limit(-999., -20.), 0.)
        self.assertEqual(motor.limit(-999., -21.), 0.)
        for invalid in (0., -1., math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError):
                Motor(stall_nm=invalid)
            with self.assertRaises(ValueError):
                Motor(no_load_rad_s=invalid)

    def test_envelope_and_negative_commands(self):
        motor = Motor()
        self.assertEqual(motor.limit(999., 0.), 30.)
        self.assertEqual(motor.limit(-999., 0.), -30.)
        self.assertEqual(motor.limit(999., 10.), 15.)
        self.assertEqual(motor.limit(999., 20.), 0.)
        self.assertEqual(motor.limit(999., 21.), 0.)
        self.assertEqual(motor.limit(-999., 21.), -30.)
        self.assertEqual(motor.limit(-999., -10.), -15.)
        self.assertEqual(motor.limit(999., -21.), 30.)
        for invalid in (math.nan, math.inf, -math.inf):
            with self.assertRaises(ValueError):
                motor.limit(invalid, 0.)
            with self.assertRaises(ValueError):
                motor.limit(0., invalid)

    def test_continuous_observation(self):
        a, b = periodic(.3), periodic(.3 + 200 * math.pi)
        for x, y in zip(a, b):
            self.assertAlmostEqual(x, y, places=12)
        self.assertAlmostEqual(periodic(0.)[1], 1.)


class RollingTests(unittest.TestCase):
    def test_rolling_thresholds_are_strict(self):
        import numpy as np
        from green_wheels.diagnostic import rolling_mask
        # Each boundary independently fails; values just inside all gates pass.
        force = np.array([[0., 0., z] for z in (5., 5.01, 5.01, 5.01, 5.01)])
        speed = np.array([.03, .02, .03, .03, .02001])
        slip = np.array([0., 0., .015, 0., .010004])
        tilt = np.array([0., 0., 0., .1, .09999])
        self.assertEqual(rolling_mask(force, speed, slip, tilt).tolist(),
                         [False, False, False, False, True])

    def test_every_wheel_and_environment_needs_its_own_evidence(self):
        from green_wheels.diagnostic import rolling_pass
        self.assertTrue(rolling_pass([[11, 11], [20, 30]]))
        for counts in ([], [[2, 2], [131, 153]], [[0, 50], [20, 30]], [[10, 10]], [[11]]):
            self.assertFalse(rolling_pass(counts), counts)

    def test_reset_audit_detects_neighbor_energy_action_counter_or_clock_changes(self):
        import numpy as np
        from green_diagnostic.evidence import compare_neighbors
        before = {k: np.array([[3., 4.], [5., 6.]]) for k in
                  ('root_qv', 'actions', 'counts', 'rolling', 'energy', 'bench_energy')}
        before['clock'] = np.array(123)
        after = {k: v.copy() for k, v in before.items()}
        after['energy'][0] = 0.
        self.assertTrue(compare_neighbors(before, after, 0)['pass'])
        for key in before:
            changed = {k: v.copy() for k, v in after.items()}
            if changed[key].ndim:
                changed[key][1, 0] += 1.
            else:
                changed[key] += 1
            self.assertFalse(compare_neighbors(before, changed, 0)['pass'], key)

    def test_loaded_rolling_rejects_air_spin_slide_lateral_load_and_tilt(self):
        import numpy as np
        from green_wheels.diagnostic import rolling_mask
        # A .18 m wheel at 2 rad/s rolls at .36 m/s; each other row violates
        # exactly one physical gate. A large lateral force supplies no normal load.
        force = np.array([[0., 0., 100.], [0., 0., 0.], [0., 0., 100.],
                          [100., 0., 0.], [0., 0., 100.], [0., 0., 100.]])
        speed = np.array([.36, .36, .36, .36, .36, 0.])
        slip = np.array([0., 0., .36, 0., 0., 0.])
        tilt = np.array([0., 0., 0., 0., .2, 0.])
        self.assertEqual(rolling_mask(force, speed, slip, tilt).tolist(),
                         [True, False, False, False, False, False])

class SourceTests(unittest.TestCase):
    def test_original_ankles_are_limited_and_unchanged(self):
        import xml.etree.ElementTree as ET
        from green_wheels.motor import audit_ankles
        root = ET.fromstring('<robot>' + ''.join(
            f'<joint name="{s}_ankle_{a}_joint" type="revolute"><axis xyz="{axis}"/><limit lower="{lo}" upper="{hi}"/></joint>'
            for s in ('left', 'right') for a, axis, lo, hi in
            [('pitch', '0 1 0', '-1.221', '.872'), ('roll', '1 0 0', '-.436', '.436')]) + '</robot>')
        original = ET.tostring(root)
        self.assertEqual(len(audit_ankles(root)), 4)
        self.assertEqual(ET.tostring(root), original)
        root[0].set('type', 'continuous')
        with self.assertRaises(ValueError):
            audit_ankles(root)

    def test_invalid_profile_rejected(self):
        import json
        import tempfile
        from pathlib import Path
        from green_wheels.motor import load_profile
        p = json.loads(Path('configs/green_wheels.json').read_text())
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'profile.json'
            p['axle_offset_m'][2] = -.18
            path.write_text(json.dumps(p))
            with self.assertRaises(ValueError):
                load_profile(path)
            p['axle_offset_m'][2] = -.25
            p['wheel_mass_kg'] = -1
            path.write_text(json.dumps(p))
            with self.assertRaises(ValueError):
                load_profile(path)


if __name__ == '__main__':
    unittest.main()
