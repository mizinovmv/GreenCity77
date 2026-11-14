"""Read-only, independent audit of actual source and prepared Green assets.

Run with source-directory, prepared-directory, executed-script as arguments.
Does not import the preparer or trust its semantic/source_unchanged booleans.
"""
import collections
import hashlib
import json
import math
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def digest(path):
    with path.open('rb') as stream:
        return hashlib.sha256(stream.read()).hexdigest()


def canonical(node):
    return ET.canonicalize(ET.tostring(node, encoding='unicode'), strip_text=True)


source, asset, script = map(Path, sys.argv[1:])
assert digest(script) == 'fe1f63725c04c6cbf4538c4bbbfe6b7b7e34e61169b2a5f50145092d89ee8092'
inventory = {p.relative_to(source).as_posix(): digest(p)
             for p in sorted(source.rglob('*')) if p.is_file()}
assert not any(p.is_symlink() for p in source.rglob('*'))
manifest = json.loads((asset / 'provenance.json').read_text())
assert manifest['source_files_sha256'] == inventory
assert manifest['source_urdf_sha256'] == digest(source / 'green_open.urdf')
assert digest(asset / 'green_open.urdf') == digest(source / 'green_open.urdf')
assert manifest['prepared_urdf_sha256'] == digest(asset / 'green_arena.urdf')
old = ET.parse(source / 'green_open.urdf').getroot()
new = ET.parse(asset / 'green_arena.urdf').getroot()
world = old.find("link[@name='world']")
floating = old.find("joint[@name='floating_base_joint']")
assert world.attrib == {'name': 'world'} and len(world) == 0
assert floating.get('type') == 'floating'
assert floating.find('parent').get('link') == 'world'
assert floating.find('child').get('link') == 'root'
assert all(float(v) == 0 for k in ('xyz', 'rpy')
           for v in floating.find('origin').get(k, '0 0 0').split())
old.remove(world)
old.remove(floating)
mesh_hashes = {}
mesh_references = collections.Counter()
for link in old.findall('link'):
    for role in ('visual', 'collision'):
        for mesh in link.findall(f'{role}/geometry/mesh'):
            name = mesh.get('filename')
            paths = [p for p in (source / name, source / 'meshes' / name) if p.is_file()]
            assert len(paths) == 1, name
            relative = paths[0].relative_to(source).as_posix()
            mesh.set('filename', relative)
            assert digest(asset / relative) == digest(paths[0]), relative
            mesh_hashes[relative] = digest(paths[0])
            mesh_references[role] += 1
assert manifest['mesh_sha256'] == mesh_hashes
# Independent canonical XML comparison includes every attribute, joint, origin,
# inertia, visual, collision, limit, mimic, and extension node, not just counts.
assert canonical(old) == canonical(new)
links = {n.get('name'): n for n in new.findall('link')}
joints = new.findall('joint')
children = [j.find('child').get('link') for j in joints]
assert len(links) == len(new.findall('link'))
assert len(children) == len(set(children))
assert set(links) - set(children) == {'root'}
assert len(set(j.get('name') for j in joints)) == len(joints)
reachable = {'root'}
while True:
    expanded = reachable | {j.find('child').get('link') for j in joints
                            if j.find('parent').get('link') in reachable}
    if expanded == reachable:
        break
    reachable = expanded
assert reachable == set(links)
assert not any(n.get('link') == 'world' for j in joints for n in j)
assert new.find("joint[@name='pelvis_fixed']").get('type') == 'fixed'
assert manifest['joint_names_and_types'] == {j.get('name'): j.get('type') for j in joints}
assert manifest['actuated_joint_names'] == [j.get('name') for j in joints
                                           if j.get('type') not in ('fixed', 'floating')]
inertials = {name: link.find('inertial') for name, link in links.items()}
assert set(inertials) == set(manifest['link_inertials_xml'])
for name, node in inertials.items():
    assert canonical(node) == canonical(ET.fromstring(manifest['link_inertials_xml'][name]))
masses = [float(n.find('mass').get('value')) for n in inertials.values()]
assert all(math.isfinite(m) and m > 0 for m in masses)
assert math.fsum(masses) == manifest['total_mass_kg'] == 80.82813888
for node in inertials.values():
    inertia = node.find('inertia')
    a, b, c, d, e, f = (float(inertia.get(k)) for k in
                         ('ixx', 'iyy', 'izz', 'ixy', 'ixz', 'iyz'))
    assert all(math.isfinite(v) for v in (a, b, c, d, e, f))
    assert min(a, a*b-d*d, a*b*c+2*d*e*f-a*f*f-b*e*e-c*d*d) > 0
assert {p.relative_to(asset).as_posix() for p in asset.rglob('*') if p.is_file()} == {
    'green_open.urdf', 'green_arena.urdf', 'provenance.json', *mesh_hashes}
assert inventory == {p.relative_to(source).as_posix(): digest(p)
                     for p in source.rglob('*') if p.is_file()}
print(json.dumps({
    'result': 'PASS', 'source': str(source), 'asset': str(asset),
    'executed_script_sha256': digest(script),
    'source_urdf_sha256': digest(source / 'green_open.urdf'),
    'prepared_urdf_sha256': digest(asset / 'green_arena.urdf'),
    'manifest_sha256': digest(asset / 'provenance.json'),
    'source_inventory': inventory, 'source_unchanged_on_repeat_inventory': True,
    'mesh_references': dict(mesh_references), 'unique_meshes': len(mesh_hashes),
    'joint_count': len(joints), 'joint_types': dict(collections.Counter(j.get('type') for j in joints)),
    'joint_names_types': {j.get('name'): j.get('type') for j in joints},
    'links_inertials': len(inertials), 'total_mass_kg': math.fsum(masses),
    'entire_canonical_xml_equal_after_only_allowed_changes': True,
    'free_root': 'root', 'pelvis_fixed': canonical(new.find("joint[@name='pelvis_fixed']")),
    'limits': 'No simulator import, dynamics, walking or parallel environments tested.'
}, indent=2))
