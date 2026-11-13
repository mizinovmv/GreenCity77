"""Input failures stop before Kit startup or artifact changes."""
import importlib.util
import os
import shutil
import xml.etree.ElementTree as ET
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/import_green_robot.py'


class ImportCommandTests(unittest.TestCase):
    def run_import(self, source, output):
        return subprocess.run([sys.executable, str(SCRIPT), str(source), str(output)],
                              capture_output=True, text=True)

    def test_rejects_unapproved_urdf_without_creating_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp) / 'input/robot.urdf', Path(tmp) / 'output'
            source.parent.mkdir()
            source.write_text('<robot name="substitute"/>')
            result = self.run_import(source, output)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('URDF SHA256 mismatch', result.stderr)
            self.assertFalse(output.exists())
            self.assertEqual(source.read_text(), '<robot name="substitute"/>')

    def test_refuses_existing_output_before_starting_kit(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_import(Path(tmp) / 'missing.urdf', Path(tmp))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('output must be a new directory', result.stderr)


@unittest.skipUnless(os.environ.get('GREEN_IMPORT_USD'), 'requires actual mlrig USD and pinned runtime')
class UsdAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location('green_import', SCRIPT)
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)
        cls.tmp = tempfile.TemporaryDirectory()
        cls.app, _ = cls.module.start_importer(Path(cls.tmp.name))
        cls.source = Path(os.environ['GREEN_IMPORT_URDF'])
        cls.robot = ET.parse(cls.source).getroot()

    def test_rejects_changed_provenance_before_output_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'input/green.urdf'
            source.parent.mkdir()
            shutil.copyfile(self.source, source)
            source.with_name('provenance.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'provenance SHA256 mismatch'):
                self.module.validate_input(source, Path(tmp) / 'output')
            self.assertFalse((Path(tmp) / 'output').exists())

    def test_actual_usd_and_rejection_of_physics_corruption(self):
        from pxr import Usd
        usd = Path(os.environ['GREEN_IMPORT_USD'])
        self.module.audit_usd(self.robot, str(usd), self.source.parent)
        for label, attribute, value in [('mass', 'physics:mass', 42.0),
                                        ('limits', 'physics:upperLimit', 0.0),
                                        ('collision', 'physics:collisionEnabled', False)]:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                destination = Path(tmp) / 'asset'
                shutil.copytree(usd.parent, destination)
                copy = destination / usd.name
                stage = Usd.Stage.Open(str(copy))
                paths = [p for p in Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies())
                         if p.GetAttribute(attribute).IsValid() and not p.IsInstanceProxy()]
                prim = next(p for p in paths if p.GetName() == 'pelvis_link') if label == 'mass' else paths[0]
                if label == 'collision':
                    prim.SetActive(False)
                else:
                    prim.GetAttribute(attribute).Set(value)
                stage.GetRootLayer().Save()
                stage = None
                with self.assertRaisesRegex(ValueError, 'USD audit'):
                    self.module.audit_usd(self.robot, str(copy), self.source.parent)


if __name__ == '__main__':
    result = unittest.main(exit=False).result
    sys.stdout.flush()
    sys.stderr.flush()
    if not result.wasSuccessful():
        os._exit(1)  # Kit teardown must not turn a failed test into exit 0.
    if os.environ.get('GREEN_IMPORT_USD'):
        print('GREEN_USD_TESTS_PASS', flush=True)
        UsdAuditTests.app.shutdown()
