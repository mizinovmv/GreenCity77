import hashlib, json, os, sys, tarfile, zipfile, tomllib, stat
from pathlib import Path
base=Path('/home/mmv/isaac_lab_arena')
root=base/'runtime/IsaacLab-Arena-main'
archives=base/'runtime-https-archives'
checks=[('IsaacLab-Arena-pinned.zip','7c10243e68d58943e7d7baee0eed02ba22069f002f2278f2c710fd30753cd73a',root),('IsaacLab-pinned.tar.gz','3c85f8a2914bd0e8ef75cd7c4a739e5f6546a055f6c8b9e12e19bd4c9811a508',root/'submodules/IsaacLab'),('Isaac-GR00T-pinned.tar.gz','9d4716387e27ca9d76d8b8bbe141e6536f3704a5ea41ea9726b5b1bbcf0438be',root/'submodules/Isaac-GR00T')]
for filename,digest,dest in checks:
    path=archives/filename
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    count=0
    if filename.endswith('.zip'):
        with zipfile.ZipFile(path) as z:
            for n in z.namelist():
                if n.endswith('/'): continue
                rel=Path(*Path(n).parts[1:])
                assert not rel.is_absolute() and '..' not in rel.parts, n
                if stat.S_ISLNK(z.getinfo(n).external_attr >> 16):
                    assert (dest/rel).is_symlink() and os.readlink(dest/rel)==z.read(n).decode()
                    continue
                assert (dest/rel).read_bytes()==z.read(n), str(rel)
                count+=1
    else:
        with tarfile.open(path) as t:
            for m in t:
                rel=Path(*Path(m.name).parts[1:])
                assert not rel.is_absolute() and '..' not in rel.parts
                if m.isfile():
                    assert (dest/rel).read_bytes()==t.extractfile(m).read(), str(rel)
                    count+=1
                elif m.issym(): assert (dest/rel).is_symlink() and os.readlink(dest/rel)==m.linkname
    print('ARCHIVE_BYTES_MATCH',filename,'regular_files',count,'sha256',digest)
lock=tomllib.loads((root/'uv.lock').read_text())
project=tomllib.loads((root/'pyproject.toml').read_text())
print('GR00T_ORIGINAL_METADATA',json.dumps(project.get('tool',{}).get('uv',{}).get('dependency-metadata',[])))
print('DEPENDENCY_GROUPS',json.dumps(project.get('dependency-groups',{})))
print('LOCK_GR00T',json.dumps([p for p in lock['package'] if p['name']=='gr00t']))
cache=base/'runtime-smoke-assets'
manifest=json.loads((cache/'manifest.json').read_text())
prefix='https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/6.2/'
from urllib.parse import urljoin
for url,entry in manifest['files'].items():
    assert url.startswith(prefix)
    p=Path(entry['path'])
    assert p.resolve().is_relative_to(cache.resolve())
    assert p==cache/url.removeprefix(prefix)
    assert p.stat().st_size==entry['bytes']
    assert hashlib.sha256(p.read_bytes()).hexdigest()==entry['sha256'], url
    for ref in entry.get('asset_paths',[]):
        if ref in manifest['native_mdl']:
            assert Path(manifest['native_mdl'][ref]).is_file()
        else: assert urljoin(url,ref) in manifest['files'], (url,ref)
print('CACHE_HASH_AND_REFERENCE_CLOSURE',len(manifest['files']),'files',sum(e['bytes'] for e in manifest['files'].values()),'bytes')
from pxr import Sdf, Usd, UsdGeom, UsdUtils
for url,entry in manifest['files'].items():
    if Path(entry['path']).suffix.lower() not in {'.usd','.usda','.usdc'}: continue
    layer=Sdf.Layer.OpenAsAnonymous(entry['path'])
    refs=set()
    def collect(ref):
        if ref: refs.add(ref)
        return ref
    UsdUtils.ModifyAssetPaths(layer,collect)
    assert sorted(refs)==entry['asset_paths'], url
    assert list(layer.GetExternalReferences())==entry['structural_references'], url
print('AUTHORED_REFERENCES_MATCH_MANIFEST; archive/source USD bytes never rewritten')
from pxr import Usd, UsdGeom
for rel in ['Isaac/Props/Mounts/SeattleLabTable/table_instanceable.usd','Isaac/Props/Blocks/DexCube/dex_cube_instanceable.usd','Isaac/IsaacLab/Robots/FrankaEmika/Legacy/panda_instanceable.usd','Isaac/Props/Mounts/Stand/stand_instanceable.usd']:
    s=Usd.Stage.Open(str(cache/rel))
    assert s and s.GetDefaultPrim() and not s.GetCompositionErrors()
    count=sum(p.IsA(UsdGeom.Mesh) for p in s.Traverse())+sum(p.IsA(UsdGeom.Mesh) for proto in s.GetPrototypes() for p in Usd.PrimRange(proto))
    bound=UsdGeom.BBoxCache(Usd.TimeCode.Default(),['default','render','proxy']).ComputeWorldBound(s.GetDefaultPrim()).GetRange()
    assert count>0 and not bound.IsEmpty()
    print('CACHE_COMPOSITION',rel,'meshes',count,'bounds',bound)
# Real verified input archives, isolated empty HOME: prove overwrite and overlap refusal.
import fcntl, subprocess, tempfile
provision=base/'issue1-scripts/provision_mlrig_sources.sh'
for locked,expected in [(False,73),(True,75)]:
    with tempfile.TemporaryDirectory(prefix='qa1-provision-') as directory:
        fixture=Path(directory)/'isaac_lab_arena/runtime'
        existing=fixture/'IsaacLab-Arena-main'
        existing.mkdir(parents=True)
        sentinel=existing/'sentinel'
        sentinel.write_text('preserve me')
        with (fixture/'provision.lock').open('w') as handle:
            if locked: fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
            result=subprocess.run(['bash',str(provision),str(archives)],env={**os.environ,'HOME':directory},capture_output=True,text=True,timeout=30)
        assert result.returncode==expected,(expected,result.returncode,result.stdout,result.stderr)
        assert sentinel.read_text()=='preserve me'
        assert not list(fixture.glob('.sources.*'))
        print('REAL_ARCHIVES_REFUSAL', 'locked' if locked else 'existing-root', 'exit',result.returncode,'sentinel preserved')
print('AUDIT_PASS')
