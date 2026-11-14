"""Independent, read-only original inspection; mutations touch temporary copies only.

Run with pinned mlrig Python: probe.py CONVERTER URDF USD SUMMARY_JSON.
Exit 1 means at least one deliberately corrupted asset escaped the product audit.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

converter, source, usd, summary = map(Path, sys.argv[1:])
spec = importlib.util.spec_from_file_location('converter', converter)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
robot = ET.parse(source).getroot()
digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
report_path = usd.parents[1] / 'conversion.json'
report = json.loads(report_path.read_text())
assert digest(report_path) == (report_path.parent / 'audit.pass').read_text().strip()
assert all(digest(Path(p)) == h for p, h in report['input_sha256'].items())
assert all(digest(report_path.parent / p) == h for p, h in report['output_sha256'].items())
with tempfile.TemporaryDirectory() as boot:
    app, version = module.start_importer(Path(boot))
    try:
        import numpy as np
        from scipy.spatial.transform import Rotation
        from pxr import Gf, Usd, UsdGeom, UsdPhysics

        stage = Usd.Stage.Open(str(usd))
        prims = list(Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies()))
        bodies = {p.GetName(): p for p in prims if p.HasAPI(UsdPhysics.RigidBodyAPI)}
        joints = {p.GetName(): p for p in prims if p.IsA(UsdPhysics.Joint)}
        collisions = [p for p in prims if p.HasAPI(UsdPhysics.CollisionAPI)]
        assert len(bodies) == 106 and len(joints) == 105
        assert sum(p.IsA(UsdGeom.Mesh) for p in prims) == 132 and len(collisions) == 58
        assert all(UsdPhysics.CollisionAPI(p).GetCollisionEnabledAttr().Get() for p in collisions)
        assert UsdPhysics.GetStageKilogramsPerUnit(stage) == 1
        assert UsdGeom.GetStageMetersPerUnit(stage) == 1
        errors = {'mass_relative': 0., 'com_absolute_m': 0., 'tensor_relative_max_component': 0.}
        for link in robot.findall('link'):
            mass = UsdPhysics.MassAPI(bodies[link.get('name')])
            inertial = link.find('inertial')
            expected_mass = float(inertial.find('mass').get('value'))
            errors['mass_relative'] = max(errors['mass_relative'], abs(mass.GetMassAttr().Get() / expected_mass - 1))
            origin = inertial.find('origin')
            xyz = np.fromstring(origin.get('xyz', '0 0 0'), sep=' ')
            errors['com_absolute_m'] = max(errors['com_absolute_m'], float(np.max(abs(np.array(mass.GetCenterOfMassAttr().Get()) - xyz))))
            v = inertial.find('inertia').attrib
            tensor = np.array([[float(v['i' + ''.join(sorted(a+b))]) for b in 'xyz'] for a in 'xyz'])
            r = Rotation.from_euler('xyz', np.fromstring(origin.get('rpy', '0 0 0'), sep=' ')).as_matrix()
            expected = r @ tensor @ r.T
            q = mass.GetPrincipalAxesAttr().Get()
            axes = Rotation.from_quat([*q.GetImaginary(), q.GetReal()]).as_matrix()
            actual = axes @ np.diag(mass.GetDiagonalInertiaAttr().Get()) @ axes.T
            errors['tensor_relative_max_component'] = max(errors['tensor_relative_max_component'], float(np.max(abs(actual-expected))/np.max(abs(expected))))
        assert errors['mass_relative'] < 2e-7 and errors['com_absolute_m'] < 1e-7
        assert errors['tensor_relative_max_component'] < 2e-6
        mimics = []
        for joint in robot.findall('joint'):
            mimic = joint.find('mimic')
            if mimic is None:
                continue
            p = joints[joint.get('name')]
            multiplier = p.GetAttribute('newton:mimicCoef1').Get()
            offset = p.GetAttribute('newton:mimicCoef0').Get() or 0.
            assert np.isclose(multiplier, float(mimic.get('multiplier', '1')), rtol=1e-6)
            assert np.isclose(offset, np.degrees(float(mimic.get('offset', '0'))), atol=1e-6)
            assert p.GetRelationship('newton:mimicJoint').GetTargets() == [joints[mimic.get('joint')].GetPath()]
            mimics.append(p.GetName())
        baseline = module.audit_usd(robot, str(usd), source.parent)
        cases = [
            ('mass', 'pelvis_link', 'physics:mass', 42.),
            ('COM', 'pelvis_link', 'physics:centerOfMass', Gf.Vec3f(1, 2, 3)),
            ('tensor', 'pelvis_link', 'physics:diagonalInertia', Gf.Vec3f(1, 2, 3)),
            ('limit', 'left_thumb_intermediate_joint', 'physics:upperLimit', 0.),
            ('axis', 'left_thumb_intermediate_joint', 'physics:axis', 'X'),
            ('frame', 'left_thumb_intermediate_joint', 'physics:localRot0', Gf.Quatf(1)),
            ('mimic_multiplier', 'left_thumb_intermediate_joint', 'newton:mimicCoef1', 0.),
            ('collision_disabled', None, 'physics:collisionEnabled', False),
            ('mass_units', None, None, None),
            ('joint_disabled', 'left_thumb_intermediate_joint', 'physics:jointEnabled', False),
            ('root_kinematic', 'root', 'physics:kinematicEnabled', True),
            ('body_disabled', 'pelvis_link', 'physics:rigidBodyEnabled', False),
            ('velocity', 'left_thumb_intermediate_joint', 'newton:velocityLimit', 0.),
            ('effort', 'left_thumb_intermediate_joint', 'drive:angular:physics:maxForce', 0.),
            ('mimic_wrong_existing_target', None, None, None),
            ('mimic_nonzero_offset', None, None, None),

        ]
        results = []
        for label, name, attr, value in cases:
            with tempfile.TemporaryDirectory() as scratch:
                target = Path(scratch) / 'asset'
                shutil.copytree(usd.parent, target)
                copy = target / usd.name
                mutated = Usd.Stage.Open(str(copy))
                if label in ('mimic_wrong_existing_target', 'mimic_nonzero_offset'):
                    prim = next(p for p in mutated.Traverse() if p.GetName() == 'left_thumb_intermediate_joint')
                    if label == 'mimic_wrong_existing_target':
                        other = next(p for p in mutated.Traverse() if p.GetName() == 'left_hip_pitch_joint')
                        prim.GetRelationship('newton:mimicJoint').SetTargets([other.GetPath()])
                    else:
                        from pxr import Sdf
                        prim.CreateAttribute('newton:mimicCoef0', Sdf.ValueTypeNames.Float).Set(0.5)
                elif label == 'mass_units':
                    UsdPhysics.SetStageKilogramsPerUnit(mutated, 1000)
                else:
                    candidates = list(Usd.PrimRange.Stage(mutated, Usd.TraverseInstanceProxies()))
                    prim = next(p for p in candidates if p.GetName() == name) if name else next(p for p in candidates if p.HasAPI(UsdPhysics.CollisionAPI) and not p.IsInstanceProxy())
                    assert prim.GetAttribute(attr).Set(value), (label, attr)
                mutated.GetRootLayer().Save()
                mutated = None
                try:
                    module.audit_usd(robot, str(copy), source.parent)
                    results.append({'mutation': label, 'rejected': False})
                except ValueError as error:
                    results.append({'mutation': label, 'rejected': True, 'reason': str(error)[:160]})
        output = dict(report_sha256=digest(report_path), importer=version,
                      independent_counts=dict(links=len(bodies), joints=len(joints), meshes=132, collisions=len(collisions), mimics=len(mimics)),
                      independent_numeric_errors=errors, builder_audit_status=baseline['status'], mutations=results)
        summary.write_text(json.dumps(output, indent=2) + '\n')
        print(json.dumps(output), flush=True)
        failed = any(not r['rejected'] for r in results)
        sys.stdout.flush()
        os._exit(1 if failed else 0)
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.stderr.flush()
        os._exit(2)
