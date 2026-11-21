"""Input failures stop before Kit startup or artifact changes."""
import copy
import hashlib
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
            # A sandbox may place .git above its entire temporary directory.
            # The destination guard then correctly rejects before reading the URDF.
            inside_git = any((parent / '.git').exists() for parent in output.parents)
            expected = 'USD output must stay outside Git' if inside_git else 'URDF SHA256 mismatch'
            self.assertIn(expected, result.stderr)
            self.assertFalse(output.exists())
            self.assertEqual(source.read_text(), '<robot name="substitute"/>')

    def test_refuses_existing_output_before_starting_kit(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_import(Path(tmp) / 'missing.urdf', Path(tmp))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('output must be a new directory', result.stderr)


class GateTests(unittest.TestCase):
    def test_documented_gate_rejects_missing_and_invalid_artifacts(self):
        doc = SCRIPT.parents[1] / 'docs/green-usd-conversion.md'
        gate = next(line.strip().removesuffix(' || status=1') for line in doc.read_text().splitlines()
                    if '(cd "$out" && test ' in line)
        for case in ('valid', 'missing_report', 'missing_pass', 'missing_both', 'empty_both',
                     'bad_digest', 'stale_digest', 'failed_status', 'invalid_json'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                report, sentinel = root / 'conversion.json', root / 'audit.pass'
                report.write_text('{"audit":{"status":"passed"}}')
                if case == 'failed_status':
                    report.write_text('{"audit":{"status":"failed"}}')
                if case == 'invalid_json':
                    report.write_text('broken')
                sentinel.write_text(hashlib.sha256(report.read_bytes()).hexdigest() + '\n')
                if case in ('missing_report', 'missing_both'):
                    report.unlink()
                if case in ('missing_pass', 'missing_both'):
                    sentinel.unlink()
                if case == 'empty_both':
                    report.write_text('')
                    sentinel.write_text('')
                if case in ('bad_digest', 'stale_digest'):
                    sentinel.write_text('broken' if case == 'bad_digest' else '0' * 64)
                result = subprocess.run(['bash', '-c', 'out="$1"; ' + gate, 'gate', tmp],
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, case == 'valid', result.stderr)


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

    def test_qa_mutations_are_rejected_including_proxy_and_mimic_data(self):
        from pxr import Sdf, Usd, UsdPhysics
        usd = Path(os.environ['GREEN_IMPORT_USD'])
        cases = ('disabled', 'disabled_proxy', 'mass_units', 'missing_mass_units', 'up_axis',
                 'mimic_multiplier', 'mimic_offset', 'mimic_target', 'mimic_missing_target',
                 'mimic_missing_multiplier', 'extra_mimic', 'invalid_mesh',
                 'disabled_fixed_joint', 'disabled_revolute_joint')
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                destination = Path(tmp) / 'asset'
                shutil.copytree(usd.parent, destination)
                path = destination / usd.name
                stage = Usd.Stage.Open(str(path))
                prims = list(Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies()))
                mimic = next(p for p in prims if p.GetName() == 'left_thumb_intermediate_joint')
                if case in ('disabled', 'disabled_proxy', 'invalid_mesh'):
                    proxy = case in ('disabled_proxy', 'invalid_mesh')
                    shape = next(p for p in prims if p.HasAPI(UsdPhysics.CollisionAPI)
                                 and p.IsInstanceProxy() == proxy and (case != 'invalid_mesh' or p.GetTypeName() == 'Mesh'))
                    shape_path = shape.GetPath()
                    ancestor = shape
                    while ancestor and not ancestor.IsInstance():
                        ancestor = ancestor.GetParent()
                    if ancestor:
                        ancestor.SetInstanceable(False)
                    shape = stage.GetPrimAtPath(shape_path)
                    if case == 'invalid_mesh':
                        shape.GetAttribute('faceVertexIndices').Set([999999999])
                    else:
                        UsdPhysics.CollisionAPI(shape).GetCollisionEnabledAttr().Set(False)
                elif case in ('disabled_fixed_joint', 'disabled_revolute_joint'):
                    schema = UsdPhysics.FixedJoint if case == 'disabled_fixed_joint' else UsdPhysics.RevoluteJoint
                    joint = next(p for p in prims if p.IsA(schema))
                    UsdPhysics.Joint(joint).GetJointEnabledAttr().Set(False)
                elif case == 'mass_units':
                    UsdPhysics.SetStageKilogramsPerUnit(stage, 1000)
                elif case == 'missing_mass_units':
                    stage.ClearMetadata('kilogramsPerUnit')
                elif case == 'up_axis':
                    stage.SetMetadata('upAxis', 'Y')
                elif case == 'mimic_target':
                    mimic.GetRelationship('newton:mimicJoint').SetTargets([Sdf.Path('/missing')])
                elif case == 'mimic_missing_target':
                    mimic.GetRelationship('newton:mimicJoint').SetTargets([])
                elif case == 'extra_mimic':
                    plain = next(p for p in prims if p.GetName() == 'left_hip_pitch_joint')
                    plain.CreateAttribute('newton:mimicCoef1', Sdf.ValueTypeNames.Float).Set(1.)
                elif case == 'mimic_missing_multiplier':
                    mimic.GetAttribute('newton:mimicCoef1').Block()
                else:
                    attribute = 'newton:mimicCoef1' if case == 'mimic_multiplier' else 'newton:mimicCoef0'
                    mimic.CreateAttribute(attribute, Sdf.ValueTypeNames.Float).Set(0. if case == 'mimic_multiplier' else 2.)
                stage.GetRootLayer().Save()
                stage = None
                with self.assertRaisesRegex(ValueError, 'USD audit'):
                    self.module.audit_usd(self.robot, str(path), self.source.parent)

    def test_mimic_offset_conversion_uses_degrees(self):
        from pxr import Sdf, Usd
        usd = Path(os.environ['GREEN_IMPORT_USD'])
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / 'asset'
            shutil.copytree(usd.parent, destination)
            path = destination / usd.name
            robot = copy.deepcopy(self.robot)
            robot.find("joint[@name='left_thumb_intermediate_joint']/mimic").set('offset', '0.5')
            stage = Usd.Stage.Open(str(path))
            prim = next(p for p in stage.Traverse() if p.GetName() == 'left_thumb_intermediate_joint')
            attr = prim.CreateAttribute('newton:mimicCoef0', Sdf.ValueTypeNames.Float)
            attr.Set(28.64788975654116)  # 0.5 rad, independently worked example.
            stage.GetRootLayer().Save()
            result = self.module.audit_usd(robot, str(path), self.source.parent)
            self.assertEqual(len(result['mimics']), 12)
            attr.Set(0.5)
            stage.GetRootLayer().Save()
            with self.assertRaisesRegex(ValueError, 'USD audit.*mimic'):
                self.module.audit_usd(robot, str(path), self.source.parent)


if __name__ == '__main__':
    result = unittest.main(exit=False).result
    sys.stdout.flush()
    sys.stderr.flush()
    if not result.wasSuccessful():
        os._exit(1)  # Kit teardown must not turn a failed test into exit 0.
    if os.environ.get('GREEN_IMPORT_USD'):
        print('GREEN_USD_TESTS_PASS', flush=True)
        UsdAuditTests.app.shutdown()
