from collections import deque
import hashlib
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urljoin, urlparse
from pxr import Sdf, Usd, UsdGeom, UsdUtils

base = Path.home() / 'isaac_lab_arena'
root_url = 'https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.2/'
cache = base / 'runtime-smoke-assets'
cache.mkdir(exist_ok=True)
seeds = ['Isaac/Props/Mounts/SeattleLabTable/table_instanceable.usd',
         'Isaac/Props/Blocks/DexCube/dex_cube_instanceable.usd',
         'Isaac/IsaacLab/Robots/FrankaEmika/Legacy/panda_instanceable.usd',
         'Isaac/Props/Mounts/Stand/stand_instanceable.usd']
queue = deque(root_url + path for path in seeds)
manifest = {}
module_paths = {}
isaacsim = base / 'runtime/IsaacLab-Arena-main/.venv/lib/python3.12/site-packages/isaacsim'
while queue:
    url = queue.popleft()
    if url in manifest:
        continue
    assert url.startswith(root_url), ('External source requires separate review', url)
    assert len(manifest) < 500
    target = cache / url.removeprefix(root_url)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + '.partial')
    print('FETCH', url, flush=True)
    subprocess.run(['curl', '-fLsS', '--connect-timeout', '10', '--max-time', '120',
                    '--retry', '2', '--retry-max-time', '240', url, '-o', str(partial)], check=True)
    os.replace(partial, target)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if target.name == 'table_instanceable.usd':
        assert digest == '479ed8fd374d8eafdedf3ca3b9d0d5981ffc6d5c5016929347f748be93d5df17'
    entry = {'path': str(target), 'sha256': digest, 'bytes': target.stat().st_size}
    manifest[url] = entry
    if target.suffix.lower() in {'.usd', '.usda', '.usdc'}:
        layer = Sdf.Layer.OpenAsAnonymous(str(target))
        assert layer
        structural = list(layer.GetExternalReferences())
        refs = set()
        def keep(ref):
            if ref:
                refs.add(ref)
            return ref
        UsdUtils.ModifyAssetPaths(layer, keep)
        entry['structural_references'] = structural
        entry['asset_paths'] = sorted(refs)
        for ref in sorted(refs):
            if ref.endswith('.mdl') and '/' not in ref and '\\' not in ref:
                if ref not in module_paths:
                    matches = list(isaacsim.rglob(ref))
                    assert matches, ('Native MDL module missing', ref)
                    module_paths[ref] = str(matches[0])
                continue
            assert not urlparse(ref).scheme, ('Authored absolute reference must be localized explicitly', url, ref)
            queue.append(urljoin(url, ref))
    (cache / 'manifest.json').write_text(json.dumps({'files': manifest, 'native_mdl': module_paths}, indent=2))
    print('CACHED', len(manifest), target.name, digest, flush=True)

for seed in seeds:
    stage = Usd.Stage.Open(str(cache / seed))
    assert stage and stage.GetDefaultPrim()
    assert not stage.GetCompositionErrors(), (seed, stage.GetCompositionErrors())
    meshes = [prim for prim in stage.Traverse() if prim.IsA(UsdGeom.Mesh)]
    # Instanceable prototypes are not included in ordinary Traverse.
    mesh_count = len(meshes) + sum(prim.IsA(UsdGeom.Mesh) for proto in stage.GetPrototypes() for prim in Usd.PrimRange(proto))
    assert mesh_count > 0, seed
    bound = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default', 'render', 'proxy']).ComputeWorldBound(stage.GetDefaultPrim())
    assert not bound.GetRange().IsEmpty(), seed
    print('COMPOSITION_VALIDATED', seed, 'mesh_count', mesh_count, 'bounds', bound.GetRange(), flush=True)
print('CACHE_COMPLETE', cache, 'files', len(manifest), flush=True)
