"""QA witnesses at the immutable-input and feasible-reset-pose boundaries."""
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from green_arena import inputs


def robot_xml(leader_limits, follower_limits, multiplier, offset):
    return ET.fromstring(f'''<robot>
      <joint name="leader" type="revolute"><limit lower="{leader_limits[0]}" upper="{leader_limits[1]}"/></joint>
      <joint name="follower" type="revolute"><limit lower="{follower_limits[0]}" upper="{follower_limits[1]}"/>
        <mimic joint="leader" multiplier="{multiplier}" offset="{offset}"/></joint>
    </robot>''')


class QAGreenInputsTests(unittest.TestCase):
    def test_negative_gearing_restricts_leader_before_reset(self):
        # follower = -2*leader + 3, follower in [0,1] => leader in [1,1.5].
        pose = inputs.initial_positions(robot_xml((0, 3), (0, 1), -2, 3))
        self.assertEqual(pose, {'leader': 1., 'follower': 1.})

    def test_impossible_mimic_limits_abort_reset_pose(self):
        with self.assertRaisesRegex(ValueError, 'Incompatible mimic limits'):
            inputs.initial_positions(robot_xml((0, 1), (3, 4), 1, 0))

    def test_missing_mesh_is_not_silently_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                inputs.verify_hashes({str(Path(tmp) / 'absent.stl'): '0' * 64})

    def test_load_rejects_changed_sentinel_input_and_output(self):
        # A complete small robot-only handoff; exercise the real load boundary.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            urdf, usd, mesh, report, sentinel = [root / n for n in
                ('robot.urdf', 'robot.usda', 'mesh.stl', 'conversion.json', 'audit.pass')]
            urdf.write_text('<robot name="qa"/>')
            usd.write_text('#usda 1.0')
            mesh.write_bytes(b'mesh fixture')
            digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
            report.write_text(json.dumps({'input_sha256': {str(mesh): digest(mesh)},
                                          'output_sha256': {usd.name: digest(usd)}}))
            report_sha = digest(report)
            sentinel.write_text(report_sha)
            pins = {str(urdf): digest(urdf), str(report): report_sha}
            with patch.multiple(inputs, ARTIFACT=root, URDF=urdf, USD=usd,
                                REPORT_SHA=report_sha, PINS=pins), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(inputs.load_inputs().get('name'), 'qa')
                for path, bad, message in (
                    (sentinel, b'wrong report', 'audit.pass'),
                    (mesh, b'corrupt mesh', 'Asset hash mismatch'),
                    (usd, b'corrupt output', 'Asset hash mismatch'),
                    (urdf, b'corrupt URDF', 'Asset hash mismatch'),
                ):
                    original = path.read_bytes()
                    path.write_bytes(bad)
                    with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, message):
                        inputs.load_inputs()
                    path.write_bytes(original)


if __name__ == '__main__':
    unittest.main()
