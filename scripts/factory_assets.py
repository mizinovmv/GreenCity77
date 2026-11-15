"""Cache only selected, revision-pinned SimReady packages; audit authored USD, not physics execution."""
import argparse
import hashlib
import json
import math
import shutil
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'configs/green_factory_collect.json'
VARIANTS = {'Physics': 'physics', 'PhysX': 'Enabled'}


def fetch(url):
    with urllib.request.urlopen(url, timeout=120) as response:
        return response.read()


def cache_package(package, revision, cache, read=fetch):
    """Verify the BOM and every listed file, including reused cache entries."""
    base = f'https://huggingface.co/datasets/nvidia/simready-assets/resolve/{revision}/{package}/'
    directory = Path(cache) / package

    def acquire(relative, expected=None):
        path = PurePosixPath(relative)
        if path.is_absolute() or '..' in path.parts or '\\' in relative:
            raise ValueError(f'Unsafe package path: {relative}')
        local = directory / relative
        data = local.read_bytes() if local.exists() else read(base + relative)
        digest = hashlib.sha256(data).hexdigest()
        if expected and digest != expected:
            raise ValueError(f'SHA256 mismatch: {relative}')
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(data)
        return relative, {'sha256': digest, 'bytes': len(data)}

    metadata = {}
    key, record = acquire('com.nvidia.simready.packaging.json')
    metadata[key] = record
    packaging = json.loads((directory / key).read_text())
    if packaging['license'] != 'CC-BY-4.0':
        raise ValueError('Unexpected package license')
    bom_entry = next(x for x in packaging['metadata'] if x['name'] == 'com.nvidia.simready.packaging.bom.json')
    key, record = acquire('.metadata/' + bom_entry['name'], bom_entry['hash']['sha256'])
    metadata[key] = record
    bom = json.loads((directory / key).read_text())
    needed = sum(x['size'] for x in bom['items'] if 'size' in x and not (directory / x['relative_path']).exists())
    if needed > shutil.disk_usage(directory).free:
        raise ValueError(f'Insufficient cache space: need {needed} bytes')
    with ThreadPoolExecutor(max_workers=4) as pool:
        for key, record in pool.map(lambda x: acquire(x['relative_path'], x['hash']['sha256']), bom['items']):
            metadata[key] = record
    for name in ['.metadata/LICENSE.txt', '.metadata/com.nvidia.simready.root_usds.json']:
        key, record = acquire(name)
        metadata[key] = record
    return {'package_id': packaging['package_id'], 'license': packaging['license'], 'files': metadata}


def inspect_asset(path):
    """Inspect all selected physics instance proxies, with dimensions in metres."""
    from pxr import Usd, UsdGeom, UsdPhysics, UsdUtils
    stage = Usd.Stage.Open(str(path))
    root = stage.GetDefaultPrim()
    for name, value in VARIANTS.items():
        variant = root.GetVariantSet(name)
        if name == 'Physics' and name not in root.GetVariantSets().GetNames():
            continue
        if value not in variant.GetVariantNames():
            raise ValueError(f'{path}: missing {name}={value}')
        variant.SetVariantSelection(value)
    prims = list(Usd.PrimRange(root, Usd.TraverseInstanceProxies()))
    bodies = [p for p in prims if p.HasAPI(UsdPhysics.RigidBodyAPI)]
    colliders = [p for p in prims if p.HasAPI(UsdPhysics.CollisionAPI)]
    unit = UsdGeom.GetStageMetersPerUnit(stage)
    box = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default', 'render', 'proxy']).ComputeWorldBound(root).ComputeAlignedRange()
    _, _, missing = UsdUtils.ComputeAllDependencies(str(path))
    # Native MDL modules use Isaac Sim's module resolver, not the core USD resolver.
    external = [x for x in missing if not x.endswith('.mdl')]
    if external:
        raise ValueError(f'Unresolved dependencies: {external}')
    initial_joints = {}
    for p in prims:
        if p.IsA(UsdPhysics.PrismaticJoint) or p.IsA(UsdPhysics.RevoluteJoint):
            joint = UsdPhysics.PrismaticJoint(p) if p.IsA(UsdPhysics.PrismaticJoint) else UsdPhysics.RevoluteJoint(p)
            scale = unit if p.IsA(UsdPhysics.PrismaticJoint) else math.pi / 180
            lower, upper = joint.GetLowerLimitAttr().Get() * scale, joint.GetUpperLimitAttr().Get() * scale
            margin = min(1e-5, (upper - lower) / 1000)  # SI; clear float32 endpoint rounding.
            initial_joints[p.GetName()] = dict(limits_si=[v if math.isfinite(v) else None for v in (lower, upper)], position_si=max(lower + margin, min(0, upper - margin)))
    return dict(initial_joints=initial_joints, meters_per_unit=unit, kilograms_per_unit=UsdPhysics.GetStageKilogramsPerUnit(stage), up_axis=str(UsdGeom.GetStageUpAxis(stage)),
                bounds_m=[[v * unit for v in box.GetMin()], [v * unit for v in box.GetMax()]],
                dimensions_m=[v * unit for v in box.GetSize()],
                variants={n: root.GetVariantSet(n).GetVariantSelection() for n in root.GetVariantSets().GetNames()},
                rigid_bodies={str(p.GetPath()): (UsdPhysics.MassAPI(p).GetMassAttr().Get() or
                    sum(UsdPhysics.MassAPI(c).GetMassAttr().Get() or 0 for c in Usd.PrimRange(p, Usd.TraverseInstanceProxies())
                        if c != p and c.HasAPI(UsdPhysics.MassAPI))) for p in bodies},
                joints={str(p.GetPath()): p.GetTypeName() for p in prims if p.IsA(UsdPhysics.Joint)},
                colliders={str(p.GetPath()): str(UsdPhysics.MeshCollisionAPI(p).GetApproximationAttr().Get())
                           if p.IsA(UsdGeom.Mesh) else p.GetTypeName() for p in colliders},
                native_mdl_modules=missing)


def author_wrench_mass_frames(stage, root_path):
    """Preserve explicit child mass properties on the owning rigid prim."""
    from pxr import Gf, Usd, UsdGeom, UsdPhysics
    if UsdGeom.GetStageMetersPerUnit(stage) != 1 or UsdPhysics.GetStageKilogramsPerUnit(stage) != 1:
        raise ValueError('Wrench mass-frame correction requires SI stage units')
    pending = []
    for name in ('jaw', 'knurl'):
        body = stage.GetPrimAtPath(root_path + f'/Geometry/{name}_01_obj_00')
        if not body or not body.HasAPI(UsdPhysics.RigidBodyAPI):
            raise ValueError(f'{name}: missing source rigid body')
        children = [p for p in Usd.PrimRange(body, Usd.TraverseInstanceProxies())
                    if p != body and p.HasAPI(UsdPhysics.MassAPI)]
        if len(children) != 1:
            raise ValueError(f'{name}: requires one explicit source mass prim')
        child = children[0]
        if child.GetParent() != body or UsdGeom.Xformable(child).GetLocalTransformation() != Gf.Matrix4d(1):
            raise ValueError(f'{name}: requires an identity direct child transform')
        mass = UsdPhysics.MassAPI(child)
        values = [mass.GetMassAttr().Get(), mass.GetCenterOfMassAttr().Get(),
                  mass.GetDiagonalInertiaAttr().Get(), mass.GetPrincipalAxesAttr().Get()]
        if not all(child.GetAttribute('physics:' + attr).HasAuthoredValueOpinion()
                   for attr in ('mass', 'centerOfMass', 'diagonalInertia', 'principalAxes')):
            raise ValueError(f'{name}: incomplete explicit source mass')
        if not (values[0] > 0 and all(v > 0 for v in values[2])
                and all(math.isfinite(v) for v in [values[0], *values[1], *values[2]])
                and abs(values[3].GetLength() - 1) < 1e-5):
            raise ValueError(f'{name}: invalid source mass properties')
        if body.HasAPI(UsdPhysics.MassAPI):
            raise ValueError(f'{name}: unexpected pre-existing rigid-body mass authoring')
        pending.append((body, child, values))
    # Validate both links before authoring either. Child properties remain untouched.
    records = []
    for body, child, values in pending:
        mass = UsdPhysics.MassAPI.Apply(body)
        for setter, value in zip((mass.CreateMassAttr, mass.CreateCenterOfMassAttr,
                                  mass.CreateDiagonalInertiaAttr, mass.CreatePrincipalAxesAttr), values):
            setter(value)
        records.append(dict(rigid_body=str(body.GetPath()), source_mass_prim=str(child.GetPath()),
                            reason='R146 native torque witness: child principalAxes omitted; '
                                   'same explicit SI tensor authored on owning rigid prim'))
    return records


def prepare(cache, audit, inspect=True):
    cache = Path(cache).resolve()
    if cache == ROOT or ROOT in cache.parents:
        raise ValueError('Heavy cache must be outside Git')
    source = json.loads(CONFIG.read_text())['asset_source']
    model = json.loads((ROOT / 'configs/factory_contact_profile.generated.json').read_text())
    (cache / 'arena').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / 'configs/factory_contact_profile.generated.usda', cache / 'arena/contact_profile.usda')
    assert hashlib.sha256((cache / 'arena/contact_profile.usda').read_bytes()).hexdigest() == model['usd_sha256']
    report = {'contact_profile': model, 'repo_id': source['repo_id'], 'revision': source['revision'],
              'inspector': 'OpenUSD 25.11; source inspection only, not PhysX execution',
              'attribution': 'NVIDIA SimReady Assets, CC-BY-4.0; original geometry unchanged.', 'assets': {}}
    for name, asset in source['assets'].items():
        print('START', name, flush=True)
        record = cache_package(asset['package'], source['revision'], cache)
        record.update(asset)
        if inspect:
            from pxr import Usd, UsdGeom, UsdPhysics
            record['inspection'] = inspect_asset(cache / asset['package'] / asset['root'])
            prepared = cache / 'arena' / (name + '.usda')
            prepared.parent.mkdir(exist_ok=True)
            stage = Usd.Stage.CreateNew(str(prepared))
            root = stage.DefinePrim('/Asset', 'Xform')
            if name in model['usd_assets']:
                root.GetReferences().AddReference('contact_profile.usda', '/Profiles/' + name)
            root.GetReferences().AddReference('../' + asset['package'] + '/' + asset['root'])
            stage.SetDefaultPrim(root)
            UsdGeom.SetStageMetersPerUnit(stage, 1)
            UsdGeom.SetStageUpAxis(stage, 'Z')
            if len(record['inspection']['rigid_bodies']) > 1:
                UsdPhysics.ArticulationRootAPI.Apply(stage.GetPrimAtPath('/Asset/Geometry/table_01_obj_00') if name == 'workbench' else root)
            if name == 'adjustable_wrench':
                root.GetVariantSets().GetVariantSet('PhysX').SetVariantSelection('Enabled')
                record['mass_frame_authoring'] = author_wrench_mass_frames(stage, '/Asset')
            stage.GetRootLayer().Save()
            record['prepared_sha256'] = hashlib.sha256(prepared.read_bytes()).hexdigest()
            record['prepared_inspection'] = inspect_asset(prepared)
            assert record['prepared_inspection']['dimensions_m'] == record['inspection']['dimensions_m'] and sorted(record['prepared_inspection']['rigid_bodies'].values()) == sorted(record['inspection']['rigid_bodies'].values()), name
        report['assets'][name] = record
        print(name, len(record['files']), 'verified files', flush=True)
        Path(audit).write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--audit', type=Path, required=True)
    parser.add_argument('--download-only', action='store_true', help='Verify packages without importing USD')
    args = parser.parse_args()
    prepare(args.cache, args.audit, not args.download_only)
