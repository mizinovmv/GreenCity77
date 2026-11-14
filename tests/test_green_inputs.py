import tempfile
import unittest
from pathlib import Path
from green_arena.inputs import verify_hashes, initial_positions, physx_mimic_coefficients


class InputTests(unittest.TestCase):
    def test_native_mimic_offset_keeps_degrees(self):
        # Independently worked: URDF offset 0.5 rad becomes USD 28.6478897565 deg.
        self.assertEqual(physx_mimic_coefficients(1.5, 28.64788975654116),
                         (-1.5, -28.64788975654116))

    def test_changed_asset_is_rejected(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'mesh'
            path.write_bytes(b'original')
            hashes = {str(path): hashlib.sha256(b'original').hexdigest()}
            verify_hashes(hashes)
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                verify_hashes(hashes)

    def test_mimic_initial_pose_obeys_limits_and_offset(self):
        import xml.etree.ElementTree as ET
        root = ET.fromstring('''<robot><joint name="a" type="revolute"><limit lower="0" upper="3"/></joint>
        <joint name="b" type="revolute"><limit lower="0" upper="1"/>
        <mimic joint="a" multiplier="2" offset="-3"/></joint></robot>''')
        pose = initial_positions(root)
        self.assertAlmostEqual(pose['a'], 1.5)
        self.assertAlmostEqual(pose['b'], 0.)

if __name__ == '__main__':
    unittest.main()
