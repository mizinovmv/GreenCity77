import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.prepare_green_robot import prepare

URDF = '''<robot name="green_open"><link name="world"/><link name="root"/>
<joint name="floating_base_joint" type="floating"><parent link="world"/>
<child link="root"/><origin xyz="0 0 0" rpy="0 0 0"/></joint>
<link name="leg"><inertial><mass value="2"/><inertia ixx="1" iyy="1" izz="1"
ixy="0" ixz="0" iyz="0"/></inertial><collision><geometry>
<mesh filename="leg.stl"/></geometry></collision></link>
<joint name="knee" type="revolute"><parent link="root"/><child link="leg"/>
<axis xyz="0 1 0"/><limit lower="-1" upper="2" effort="5" velocity="3"/>
<mimic joint="drive" multiplier="-1" offset="0.2"/></joint></robot>'''


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.source = self.base / 'source'
        (self.source / 'meshes').mkdir(parents=True)
        (self.source / 'meshes/leg.stl').write_bytes(b'asset geometry')
        self.original = self.source / 'green_open.urdf'
        self.original.write_text(URDF)
        self.destination = self.base / 'ready'

    def fails_cleanly(self, error):
        before = {str(p): p.read_bytes() for p in self.source.rglob('*') if p.is_file()}
        with self.assertRaises(error):
            prepare(self.source, self.destination)
        self.assertFalse(self.destination.exists())
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.source.rglob('*') if p.is_file()})
        self.assertEqual(sorted(p.name for p in self.base.iterdir()), ['source'])

    def test_copy_failure_never_publishes(self):
        with patch('scripts.prepare_green_robot.shutil.copyfile', side_effect=OSError('disk full')):
            self.fails_cleanly(OSError)

    def test_missing_mesh(self):
        (self.source / 'meshes/leg.stl').unlink()
        self.fails_cleanly(FileNotFoundError)

    def test_unexpected_world_attachment(self):
        self.original.write_text(URDF.replace('</robot>', '<joint name="floor" type="fixed"><parent link="world"/><child link="leg"/></joint></robot>'))
        self.fails_cleanly(ValueError)

    def test_unsafe_references_and_symlinks(self):
        for filename in ('../outside.stl', '/tmp/leg.stl', 'package://robot/leg.stl'):
            with self.subTest(filename=filename):
                self.original.write_text(URDF.replace('leg.stl', filename))
                self.fails_cleanly(ValueError)
        self.original.write_text(URDF)
        (self.source / 'meshes/leg.stl').unlink()
        (self.source / 'meshes/leg.stl').symlink_to(self.original)
        self.fails_cleanly(ValueError)

    def test_racing_destination_is_not_replaced(self):
        from scripts.prepare_green_robot import publish
        stage = self.base / 'stage'
        stage.mkdir()
        self.destination.mkdir()
        with self.assertRaises(FileExistsError):
            publish(stage, self.destination)
        self.assertTrue(stage.is_dir())
        self.assertTrue(self.destination.is_dir())

    def test_existing_destination_is_untouched(self):
        self.destination.mkdir()
        (self.destination / 'keep').write_text('keep')
        with self.assertRaises(FileExistsError):
            prepare(self.source, self.destination)
        self.assertEqual((self.destination / 'keep').read_text(), 'keep')

    def test_preserves_model_and_only_copies_robot_inputs(self):
        (self.source / 'old_policy.py').write_text('forbidden')
        prepare(self.source, self.destination)
        manifest = json.loads((self.destination / 'provenance.json').read_text())
        self.assertEqual(manifest['actuated_joint_names'], ['knee'])
        self.assertEqual(manifest['total_mass_kg'], 2)
        self.assertTrue(manifest['source_unchanged'])
        self.assertFalse((self.destination / 'old_policy.py').exists())
        prepared = (self.destination / 'green_arena.urdf').read_text()
        self.assertIn('meshes/leg.stl', prepared)
        self.assertIn('multiplier="-1"', prepared)
        self.assertNotIn('floating_base_joint', prepared)
        self.assertEqual(self.original.read_text(), URDF)
