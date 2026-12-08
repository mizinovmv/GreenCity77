"""Independent asset-preparation contract checks; no simulator or robot meshes."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from scripts.prepare_green_robot import prepare


MODEL = '''<robot name="qa_green">
<link name="world"/><link name="root"/>
<joint name="floating_base_joint" type="floating"><parent link="world"/>
<child link="root"/><origin xyz="0 0 0" rpy="0 0 0"/></joint>
<link name="arm"><inertial><origin xyz="0.1 -0.2 0.3" rpy="0.2 0 0"/>
<mass value="2.5"/><inertia ixx="2" iyy="3" izz="4" ixy="0.1" ixz="0.2" iyz="0.3"/>
</inertial><visual><origin xyz="1 2 3"/><geometry><mesh filename="arm.stl" scale="1 2 3"/>
</geometry></visual><collision><geometry><mesh filename="meshes/collision.stl"/>
</geometry></collision></link>
<link name="finger"><inertial><mass value="0.5"/>
<inertia ixx="1" iyy="1" izz="1" ixy="0" ixz="0" iyz="0"/></inertial></link>
<joint name="drive" type="revolute"><parent link="root"/><child link="arm"/>
<origin xyz="0 0 0.5" rpy="0.1 0.2 0.3"/><axis xyz="0 -1 0"/>
<limit lower="-1.2" upper="2.3" effort="45" velocity="6.7"/>
<dynamics damping="0.02" friction="0.03"/></joint>
<joint name="follower" type="revolute"><parent link="arm"/><child link="finger"/>
<axis xyz="1 0 0"/><limit lower="-2" upper="1" effort="4" velocity="2"/>
<mimic joint="drive" multiplier="-0.5" offset="0.25"/></joint></robot>'''


def file_bytes(directory):
    return {p.relative_to(directory).as_posix(): p.read_bytes()
            for p in directory.rglob('*') if p.is_file()}


class IndependentPreparationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.source = self.base / 'source'
        (self.source / 'meshes').mkdir(parents=True)
        (self.source / 'green_open.urdf').write_text(MODEL)
        (self.source / 'meshes/arm.stl').write_bytes(b'visual fixture')
        (self.source / 'meshes/collision.stl').write_bytes(b'collision fixture')
        self.destination = self.base / 'ready'

    def assert_failure_preserves_inputs(self, error, message):
        before = file_bytes(self.source)
        with self.assertRaisesRegex(error, message):
            prepare(self.source, self.destination)
        self.assertEqual(file_bytes(self.source), before)
        self.assertEqual(sorted(p.name for p in self.base.iterdir()), ['source'])

    def test_cli_preserves_exact_model_and_provenance(self):
        before = file_bytes(self.source)
        cli = Path(__file__).resolve().parents[1] / 'scripts/prepare_green_robot.py'
        result = subprocess.run([sys.executable, str(cli), str(self.source),
                                 str(self.destination)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['num_joints'], 2)
        expected = ET.fromstring(MODEL)
        expected.remove(expected.find("link[@name='world']"))
        expected.remove(expected.find("joint[@name='floating_base_joint']"))
        expected.find('.//visual/geometry/mesh').set('filename', 'meshes/arm.stl')
        actual = ET.parse(self.destination / 'green_arena.urdf').getroot()
        # Canonical XML oracle is independent of the product's semantic() function.
        self.assertEqual(ET.canonicalize(ET.tostring(actual, encoding='unicode')),
                         ET.canonicalize(ET.tostring(expected, encoding='unicode')))
        manifest = json.loads((self.destination / 'provenance.json').read_text())
        hashes = {p: hashlib.sha256(b).hexdigest() for p, b in before.items()}
        self.assertEqual(manifest['source_files_sha256'], hashes)
        self.assertEqual(manifest['mesh_sha256'], {p: hashes[p] for p in
                         ('meshes/arm.stl', 'meshes/collision.stl')})
        self.assertEqual(manifest['prepared_urdf_sha256'], hashlib.sha256(
            (self.destination / 'green_arena.urdf').read_bytes()).hexdigest())
        self.assertEqual(manifest['joint_names_and_types'],
                         {'drive': 'revolute', 'follower': 'revolute'})
        self.assertEqual(manifest['total_mass_kg'], 3.0)
        self.assertEqual(file_bytes(self.source), before)
        for name, data in before.items():
            self.assertEqual((self.destination / name).read_bytes(), data)

    def test_late_copy_failure_cleans_populated_staging(self):
        copy = shutil.copy2

        def fail_on_collision(source, destination):
            if Path(source).name == 'collision.stl':
                Path(destination).write_bytes(b'partial copy')
                raise OSError('injected late disk failure')
            return copy(source, destination)

        with patch('scripts.prepare_green_robot.shutil.copy2', side_effect=fail_on_collision):
            self.assert_failure_preserves_inputs(OSError, 'late disk failure')

    def test_corrupt_copy_never_publishes(self):
        copy = shutil.copy2

        def corrupt(source, destination):
            copy(source, destination)
            if Path(source).name == 'arm.stl':
                Path(destination).write_bytes(b'wrong mesh bytes')

        with patch('scripts.prepare_green_robot.shutil.copy2', side_effect=corrupt):
            self.assert_failure_preserves_inputs(ValueError, 'Copy hash mismatch')

    def test_post_write_validation_failure_never_publishes(self):
        write = ET.ElementTree.write

        def corrupt(tree, path, *args, **kwargs):
            write(tree, path, *args, **kwargs)
            if isinstance(path, Path):
                path.write_text(path.read_text().replace('effort="45"', 'effort="999"'))

        with patch('scripts.prepare_green_robot.ET.ElementTree.write', new=corrupt):
            self.assert_failure_preserves_inputs(ValueError, 'semantic model change')

    def test_nonidentity_or_physical_world_is_rejected(self):
        for index, changed in enumerate((MODEL.replace('xyz="0 0 0"', 'xyz="0 0 0.01"', 1),
                                        MODEL.replace('<link name="world"/>',
                                                      '<link name="world"><collision/></link>'),
                                        MODEL.replace('type="floating"', 'type="fixed"', 1))):
            with self.subTest(case=index):
                (self.source / 'green_open.urdf').write_text(changed)
                try:
                    self.assert_failure_preserves_inputs(ValueError, 'world|floating|origin')
                finally:
                    if self.destination.exists():
                        shutil.rmtree(self.destination)

    def test_ambiguous_mesh_is_rejected(self):
        (self.source / 'arm.stl').write_bytes(b'different visual fixture')
        self.assert_failure_preserves_inputs(ValueError, 'Ambiguous mesh')

    def test_destination_inside_source_is_rejected_without_writes(self):
        self.destination = self.source / 'nested' / 'ready'
        self.assert_failure_preserves_inputs(ValueError, 'outside source')

    def test_racing_destination_preserved_and_staging_cleaned(self):
        before = file_bytes(self.source)
        copy = shutil.copy2

        def competing_writer(source, destination):
            result = copy(source, destination)
            if Path(source).name == 'collision.stl':
                self.destination.mkdir()
                (self.destination / 'owner').write_bytes(b'another worker')
            return result

        with patch('scripts.prepare_green_robot.shutil.copy2', side_effect=competing_writer):
            with self.assertRaises(FileExistsError):
                prepare(self.source, self.destination)
        self.assertEqual(file_bytes(self.destination), {'owner': b'another worker'})
        self.assertEqual(file_bytes(self.source), before)
        self.assertEqual(sorted(p.name for p in self.base.iterdir()), ['ready', 'source'])


if __name__ == '__main__':
    unittest.main()
