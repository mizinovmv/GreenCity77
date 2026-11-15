import math
import unittest
from green_wheels.motor import Motor, periodic


class MotorTests(unittest.TestCase):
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
