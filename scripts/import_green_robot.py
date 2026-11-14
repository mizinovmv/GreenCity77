#!/usr/bin/env python3
"""Convert only the audited Green URDF using the installed Sim 6.2 importer."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
import os
import sys
import xml.etree.ElementTree as ET
from dataclasses import asdict
from pathlib import Path

PROVENANCE_SHA256 = 'a61fd824cc386906c4e1fed7128309a6382a83f365df5924707af600ded26335'
URDF_SHA256 = 'f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2'


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_input(source, output):
    """Reject changed inputs and destinations that could overwrite artifacts."""
    if output.exists() or source.parent == output or source.is_relative_to(output):
        raise ValueError('output must be a new directory outside the input tree')
    if output.is_relative_to(source.parent):
        raise ValueError('output must be a new directory outside the input tree')
    if any((parent / '.git').exists() for parent in (output, *output.parents)):
        raise ValueError('USD output must stay outside Git')
    if sha256(source) != URDF_SHA256:
        raise ValueError('URDF SHA256 mismatch')
    provenance = source.with_name('provenance.json')
    if sha256(provenance) != PROVENANCE_SHA256:
        raise ValueError('provenance SHA256 mismatch')
    record = json.loads(provenance.read_text())
    if (record['prepared_urdf_sha256'] != URDF_SHA256
            or record['semantic_comparison_passed'] is not True
            or record['source_unchanged'] is not True or record['root_link'] != 'root'):
        raise ValueError('unapproved provenance')
    robot = ET.parse(source).getroot()
    hashes = {str(source): URDF_SHA256, str(provenance): sha256(provenance)}
    for mesh in robot.findall('.//mesh'):
        relative = mesh.attrib['filename']
        path = (source.parent / relative).resolve()
        if not path.is_relative_to(source.parent) or sha256(path) != record['mesh_sha256'][relative]:
            raise ValueError(f'mesh SHA256 mismatch: {relative}')
        hashes[str(path)] = record['mesh_sha256'][relative]
    return robot, hashes


def start_importer(output):
    """Start only the installed importer dependencies, without rendering or registry."""
    if metadata.version('isaacsim') != '6.2.0.0' or metadata.version('isaaclab') != '28.0.0':
        raise ValueError('requires pinned Sim 6.2.0.0 / Lab package 28.0.0 (source 3.0.0)')
    import tomllib
    root = Path(metadata.distribution('isaacsim').locate_file('isaacsim'))
    extension = root / 'exts/isaacsim.asset.importer.urdf'
    version = tomllib.loads((extension / 'config/extension.toml').read_text())['package']['version']
    if version != '3.11.12':
        raise ValueError(f'unexpected importer version: {version}')
    experience = output / 'green_import.kit'
    experience.write_text('[package]\ntitle="Green import only"\nversion="0.1.0"\n'
                          '[dependencies]\n"isaacsim.asset.importer.urdf"={}\n'
                          '[settings]\napp.window.enabled=false\napp.renderer.enabled=false\n'
                          'app.extensions.registryEnabled=false\napp.extensions.syncRegistryEnabled=false\n')
    import isaacsim  # noqa: F401 -- bootstraps the bundled kernel
    from kit_app import KitApp
    app = KitApp()
    args = [str(experience), '--no-window']
    for path in ('exts', 'extscache', 'kit/exts', 'kit/extscore'):
        args.extend(['--ext-folder', str(root / path)])
    app.startup(args)
    return app, version


def audit_usd(robot, usd, source_dir):
    """Compare composed USD physics to URDF, including principal-axis inertia."""
    import numpy as np
    from scipy.spatial.transform import Rotation
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics, UsdUtils

    def equal(actual, expected, label, atol=1e-7):
        if not np.allclose(actual, expected, rtol=2e-5, atol=atol):
            raise ValueError(f'USD audit {label}: {actual} != {expected}')

    def rotation(quat):
        return np.asarray(Gf.Matrix3d(quat)).T

    def numbers(element, key, default='0 0 0'):
        return np.fromstring(element.get(key, default), sep=' ') if element is not None else np.zeros(3)

    stage = Usd.Stage.Open(usd)
    if not stage or not stage.GetDefaultPrim():
        raise ValueError('USD audit: missing stage/default prim')
    if not all(stage.HasAuthoredMetadata(key) for key in ('metersPerUnit', 'kilogramsPerUnit', 'upAxis')):
        raise ValueError('USD audit missing physical stage metadata')
    equal(UsdGeom.GetStageMetersPerUnit(stage), 1, 'metres')
    equal(UsdPhysics.GetStageKilogramsPerUnit(stage), 1, 'kilograms')
    if UsdGeom.GetStageUpAxis(stage) != 'Z':
        raise ValueError('USD audit up axis must remain Z')
    layers, assets, unresolved = UsdUtils.ComputeAllDependencies(Sdf.AssetPath(usd))
    if unresolved or any(not Path(p).is_file() for p in assets):
        raise ValueError(f'USD audit unresolved assets: {unresolved}, {assets}')
    prims = list(Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies()))
    bodies = {p.GetName(): p for p in prims if p.HasAPI(UsdPhysics.RigidBodyAPI)}
    joints = {p.GetName(): p for p in prims if p.IsA(UsdPhysics.Joint)}
    if set(bodies) != {e.get('name') for e in robot.findall('link')}:
        raise ValueError('USD audit link set changed (merging is forbidden)')
    if set(joints) != {e.get('name') for e in robot.findall('joint')}:
        raise ValueError('USD audit joint set changed (world joint/merging)')
    collision_prims = {name: [] for name in bodies}
    for prim in prims:
        if not prim.HasAPI(UsdPhysics.CollisionAPI):
            continue
        if (not prim.IsActive() or not prim.IsDefined() or not prim.IsLoaded()
                or not prim.IsA(UsdGeom.Gprim)
                or UsdPhysics.CollisionAPI(prim).GetCollisionEnabledAttr().Get() is not True):
            raise ValueError(f'USD audit disabled/invalid collision: {prim.GetPath()}')
        if prim.IsA(UsdGeom.Mesh):
            mesh = UsdGeom.Mesh(prim)
            points = mesh.GetPointsAttr().Get()
            counts, indices = mesh.GetFaceVertexCountsAttr().Get(), mesh.GetFaceVertexIndicesAttr().Get()
            if (not points or not counts or not indices or not np.isfinite(points).all()
                    or not UsdGeom.Mesh.ValidateTopology(indices, counts, len(points))[0]):
                raise ValueError(f'USD audit invalid collision mesh: {prim.GetPath()}')
        parent = prim.GetParent()
        while parent and not parent.HasAPI(UsdPhysics.RigidBodyAPI):
            parent = parent.GetParent()
        if not parent:
            raise ValueError(f'USD audit collision without rigid body: {prim.GetPath()}')
        collision_prims[parent.GetName()].append(prim)
    mappings, collision_mapping = {}, {}
    bbox = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default', 'guide', 'render', 'proxy'])
    for link in robot.findall('link'):
        name = link.get('name')
        prim = bodies[name]
        mappings[name] = str(prim.GetPath())
        body = UsdPhysics.RigidBodyAPI(prim)
        if body.GetKinematicEnabledAttr().Get() or not body.GetRigidBodyEnabledAttr().Get():
            raise ValueError(f'USD audit non-dynamic body: {name}')
        inertial = link.find('inertial')
        mass = UsdPhysics.MassAPI(prim)
        equal(mass.GetMassAttr().Get(), float(inertial.find('mass').get('value')), name + ':mass', 1e-12)
        equal(mass.GetCenterOfMassAttr().Get(), numbers(inertial.find('origin'), 'xyz'), name + ':COM')
        values = inertial.find('inertia').attrib
        tensor = np.array([[float(values['i' + a + b if a <= b else 'i' + b + a])
                            for b in 'xyz'] for a in 'xyz'])
        source_rotation = Rotation.from_euler('xyz', numbers(inertial.find('origin'), 'rpy')).as_matrix()
        axes = rotation(mass.GetPrincipalAxesAttr().Get())
        equal(axes @ np.diag(mass.GetDiagonalInertiaAttr().Get()) @ axes.T,
              source_rotation @ tensor @ source_rotation.T, name + ':inertia',
              max(abs(tensor).max() * 2e-6, 1e-15))
        collisions = collision_prims[name]
        if len(collisions) != len(link.findall('collision')):
            raise ValueError(f'USD audit collision count: {name}')
        remaining = list(collisions)
        collision_mapping[name] = []
        for index, collision in enumerate(link.findall('collision')):
            geometry = list(collision.find('geometry'))[0]
            kind = geometry.tag
            if kind == 'mesh':
                data = (source_dir / geometry.get('filename')).read_bytes()
                count = int.from_bytes(data[80:84], 'little')
                if len(data) == 84 + count * 50:
                    triangles = np.ndarray((count, 9), dtype='<f4', buffer=data, offset=96, strides=(50, 4))
                    points = triangles.reshape(-1, 3)
                else:
                    points = np.array([list(map(float, line.split()[1:])) for line in data.decode().splitlines()
                                       if line.strip().startswith('vertex ')])
                points = points * numbers(geometry, 'scale', '1 1 1')
                low, high = points.min(0), points.max(0)
            elif kind == 'box':
                high = numbers(geometry, 'size') / 2
                low = -high
            elif kind in ('sphere', 'cylinder'):
                radius = float(geometry.get('radius'))
                high = np.array([radius, radius, radius if kind == 'sphere' else float(geometry.get('length')) / 2])
                low = -high
            else:
                raise ValueError(f'USD audit unsupported collision: {kind}')
            r = Rotation.from_euler('xyz', numbers(collision.find('origin'), 'rpy')).as_matrix()
            center = r @ ((low + high) / 2) + numbers(collision.find('origin'), 'xyz')
            half = abs(r) @ ((high - low) / 2)
            expected = np.array([center - half, center + half])
            schema = dict(mesh='Mesh', box='Cube', sphere='Sphere', cylinder='Cylinder')[kind]
            matches = []
            for candidate in remaining:
                bounds = bbox.ComputeRelativeBound(candidate, prim).ComputeAlignedRange()
                actual = np.array([bounds.GetMin(), bounds.GetMax()])
                if (candidate.GetTypeName() == schema and np.allclose(actual, expected, rtol=2e-5, atol=5e-6)
                        and (kind != 'mesh' or Path(geometry.get('filename')).stem in str(candidate.GetPath()))):
                    matches.append((candidate, actual))
            if not matches:
                raise ValueError(f'USD audit collision shape/bounds: {name}[{index}] {kind} {expected}')
            candidate, actual = matches[0]
            remaining.remove(candidate)
            collision_mapping[name].append(dict(source_index=index, shape=kind, usd=str(candidate.GetPath()),
                                                source_bounds=expected.tolist(), usd_bounds=actual.tolist(),
                                                source_geometry=dict(geometry.attrib)))
    mimic_mapping = {}
    for element in robot.findall('joint'):
        name, kind = element.get('name'), element.get('type')
        prim = joints[name]
        joint = UsdPhysics.Joint(prim)
        if joint.GetJointEnabledAttr().Get() is not True:
            raise ValueError(f'USD audit disabled joint: {name}')
        for index, tag in enumerate(('parent', 'child')):
            targets = prim.GetRelationship(f'physics:body{index}').GetTargets()
            if list(map(str, targets)) != [mappings[element.find(tag).get('link')]]:
                raise ValueError(f'USD audit joint body/world anchor: {name}')
        r0, r1 = rotation(joint.GetLocalRot0Attr().Get()), rotation(joint.GetLocalRot1Attr().Get())
        expected_rotation = Rotation.from_euler('xyz', numbers(element.find('origin'), 'rpy')).as_matrix()
        equal(r0 @ r1.T, expected_rotation, name + ':joint frame', 5e-6)
        equal(np.asarray(joint.GetLocalPos0Attr().Get()) - r0 @ r1.T @ joint.GetLocalPos1Attr().Get(),
              numbers(element.find('origin'), 'xyz'), name + ':joint position')
        mimic = element.find('mimic')
        relationship = prim.GetRelationship('newton:mimicJoint')
        coefficients = [prim.GetAttribute('newton:mimicCoef' + str(i)) for i in (0, 1)]
        has_mimic = ('NewtonMimicAPI' in prim.GetAppliedSchemas()
                     or (relationship and relationship.HasAuthoredTargets())
                     or any(attr and attr.HasAuthoredValueOpinion() for attr in coefficients))
        if mimic is None:
            if has_mimic:
                raise ValueError(f'USD audit extra mimic: {name}')
        else:
            target = mimic.get('joint')
            if (not has_mimic or 'NewtonMimicAPI' not in prim.GetAppliedSchemas()
                    or target not in joints or not relationship
                    or relationship.GetTargets() != [joints[target].GetPath()]):
                raise ValueError(f'USD audit mimic target/schema: {name}')
            offset = coefficients[0].Get() if coefficients[0] else None
            multiplier = coefficients[1].Get() if coefficients[1] else None
            if offset is None and coefficients[0] and coefficients[0].HasAuthoredValueOpinion():
                raise ValueError(f'USD audit blocked mimic offset: {name}')
            if multiplier is None:
                raise ValueError(f'USD audit missing mimic multiplier: {name}')
            expected_offset = float(mimic.get('offset', '0'))
            if kind == 'revolute':
                expected_offset = np.degrees(expected_offset)
            equal(0. if offset is None else offset, expected_offset, name + ':mimic offset')
            equal(multiplier, float(mimic.get('multiplier', '1')), name + ':mimic multiplier')
            mimic_mapping[name] = dict(target=str(joints[target].GetPath()), multiplier=multiplier,
                                       offset=0. if offset is None else offset,
                                       offset_unit='degrees' if kind == 'revolute' else 'metres')
        if kind == 'fixed':
            if not prim.IsA(UsdPhysics.FixedJoint):
                raise ValueError(f'USD audit fixed joint type: {name}')
            continue
        if kind != 'revolute' or not prim.IsA(UsdPhysics.RevoluteJoint):
            raise ValueError(f'USD audit unsupported/changed joint type: {name}')
        revolute = UsdPhysics.RevoluteJoint(prim)
        axis = np.eye(3)['XYZ'.index(revolute.GetAxisAttr().Get())]
        equal(r1 @ axis, numbers(element.find('axis'), 'xyz', '1 0 0'), name + ':axis', 1e-6)
        limit = element.find('limit')
        equal([revolute.GetLowerLimitAttr().Get(), revolute.GetUpperLimitAttr().Get()],
              np.degrees([float(limit.get('lower')), float(limit.get('upper'))]), name + ':limits')
        equal(prim.GetAttribute('drive:angular:physics:maxForce').Get(), float(limit.get('effort')), name + ':effort')
        equal(prim.GetAttribute('newton:velocityLimit').Get(), np.degrees(float(limit.get('velocity'))), name + ':velocity')
    roots = [p for p in prims if p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    if roots != [bodies['root']]:
        raise ValueError('USD audit articulation root changed')
    meshes = [p for p in prims if p.IsA(UsdGeom.Mesh)]
    if not meshes or any(not UsdGeom.Mesh(p).GetPointsAttr().Get() for p in meshes):
        raise ValueError('USD audit empty mesh geometry')
    return dict(status='passed', links=mappings, joints=len(joints), meshes=len(meshes),
                mimics=mimic_mapping, kilograms_per_unit=UsdPhysics.GetStageKilogramsPerUnit(stage),
                resolved_layers=len(layers), collisions=collision_mapping, free_root=True, merge_fixed_joints=False,
                physics_variant=stage.GetDefaultPrim().GetVariantSet('Physics').GetVariantSelection(),
                note='Authored USD audit only; no dynamics, reset, locomotion or Arena integration tested')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('urdf', type=Path)
    parser.add_argument('output', type=Path, help='new directory outside the input tree and Git')
    args = parser.parse_args()
    source, output = args.urdf.resolve(), args.output.resolve()
    robot, inputs = validate_input(source, output)
    output.mkdir(parents=True, exist_ok=False)
    app, version = start_importer(output)
    try:
        from isaacsim.asset.importer.urdf import URDFImporter, URDFImporterConfig
        config = URDFImporterConfig(urdf_path=str(source), usd_path=str(output),
                                    fix_base=False, merge_fixed_joints=False, merge_mesh=False,
                                    link_density=None, collision_from_visuals=False,
                                    run_asset_transformer=True, run_multi_physics_conversion=True)
        usd = URDFImporter(config).import_urdf()
        if not usd or not Path(usd).is_file():
            raise RuntimeError('importer produced no USD')
        from pxr import Usd
        stage = Usd.Stage.Open(usd)
        stage.GetDefaultPrim().GetVariantSet('Physics').SetVariantSelection('physics')
        stage.GetRootLayer().Save()
        stage = None
        report = dict(input_sha256=inputs, importer_version=version, options=asdict(config), usd=usd,
                      command=[sys.executable, *sys.argv], script_sha256=sha256(Path(__file__)),
                      packages={p: metadata.version(p) for p in ('isaacsim', 'isaaclab', 'isaaclab_arena', 'torch')})
        # The audit is required before this report can claim success.
        report['audit'] = audit_usd(robot, usd, source.parent)
        for path, digest in inputs.items():
            if sha256(Path(path)) != digest:
                raise RuntimeError(f'input changed during conversion: {path}')
        report['output_sha256'] = {str(p.relative_to(output)): sha256(p)
                                   for p in sorted(output.rglob('*')) if p.is_file()}
        (output / 'conversion.json').write_text(json.dumps(report, indent=2) + '\n')
        (output / 'audit.pass').write_text(sha256(output / 'conversion.json') + '\n')
        print('GREEN_USD_AUDIT_PASS', output / 'conversion.json', flush=True)
    except BaseException:
        import traceback
        traceback.print_exc()
        sys.stderr.flush()
        # Kit shutdown can mask a pending Python failure with exit 0.
        os._exit(1)
    finally:
        app.shutdown()


if __name__ == '__main__':
    main()
