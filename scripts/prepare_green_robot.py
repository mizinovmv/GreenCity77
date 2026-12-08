#!/usr/bin/env python3
"""Prepare Green robot inputs only; audit structure, never claim physics validation.

Linux publication uses renameat2(RENAME_NOREPLACE); no simulator dependencies.
"""
import argparse
import copy
import ctypes
import hashlib
import json
import math
import os
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inventory(source):
    result = {}
    for path in sorted(source.rglob('*')):
        if path.is_symlink() or not (path.is_file() or path.is_dir()):
            raise ValueError(f'Unsafe source entry: {path}')
        if path.is_file():
            result[path.relative_to(source).as_posix()] = sha(path)
    return result


def semantic(node):
    return (node.tag, sorted(node.attrib.items()), (node.text or '').strip(),
            [semantic(child) for child in node])


def publish(stage, destination):
    # Atomic directory publication without overwriting even a racing empty directory.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100, os.fsencode(stage), -100, os.fsencode(destination), 1):
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(destination))


def prepare(source: Path, destination: Path) -> None:
    source = source.resolve(strict=True)
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f'Refusing to overwrite: {destination}')
    if destination.resolve().is_relative_to(source):
        raise ValueError('Destination must be outside source')
    before = inventory(source)
    original = source / 'green_open.urdf'
    tree = ET.parse(original)
    robot = tree.getroot()
    expected = copy.deepcopy(robot)
    world = robot.find("link[@name='world']")
    floating = robot.find("joint[@name='floating_base_joint']")
    if (world is None or list(world) or world.attrib != {'name': 'world'}
            or floating is None or floating.get('type') != 'floating'
            or floating.find('parent') is None or floating.find('child') is None
            or floating.find('parent').get('link') != 'world'
            or floating.find('child').get('link') != 'root'):
        raise ValueError('Unexpected synthetic world/floating-base structure')
    origin = floating.find('origin')
    if origin is not None and any(float(v) != 0 for key in ('xyz', 'rpy')
                                  for v in origin.get(key, '0 0 0').split()):
        raise ValueError('Nonidentity floating origin requires explicit review')
    for joint in robot.findall('joint'):
        if joint is not floating and any(n.get('link') == 'world' for n in joint):
            raise ValueError('Unexpected world attachment')
    meshes = {}
    for mesh in robot.iter('mesh'):
        name = mesh.attrib['filename']
        relative = Path(name)
        if (relative.is_absolute() or '..' in relative.parts or ':' in name
                or '\\' in name or not relative.parts):
            raise ValueError(f'Unsafe mesh reference: {name}')
        candidates = {p for p in (source / relative, source / 'meshes' / relative) if p.is_file()}
        if not candidates:
            raise FileNotFoundError(f'Missing mesh: {name}')
        if len(candidates) != 1:
            raise ValueError(f'Ambiguous mesh: {name}')
        path = candidates.pop()
        resolved = path.relative_to(source).as_posix()
        mesh.set('filename', resolved)
        meshes[resolved] = before[resolved]
    robot.remove(floating)
    robot.remove(world)
    # Compare the entire XML semantics after ONLY the permitted transformations.
    expected.remove(expected.find("link[@name='world']"))
    expected.remove(expected.find("joint[@name='floating_base_joint']"))
    for old, new in zip(expected.iter('mesh'), robot.iter('mesh')):
        old.set('filename', new.get('filename'))
    links = [n.get('name') for n in robot.findall('link')]
    joints = robot.findall('joint')
    children = [j.find('child').get('link') for j in joints]
    if (len(set(links)) != len(links) or len(set(children)) != len(children)
            or set(links) - set(children) != {'root'}):
        raise ValueError('Model must have one free root and unique links/parents')
    reachable = {'root'}
    for _ in links:
        reachable.update(j.find('child').get('link') for j in joints
                         if j.find('parent').get('link') in reachable)
    if reachable != set(links):
        raise ValueError('Disconnected or cyclic joint tree')
    inertials = {link.get('name'): ET.tostring(link.find('inertial'), encoding='unicode')
                 for link in robot.findall('link') if link.find('inertial') is not None}
    masses = [float(n.get('value')) for n in robot.findall('link/inertial/mass')]
    if not all(math.isfinite(m) and m > 0 for m in masses):
        raise ValueError('Invalid link mass')
    warnings = []
    for link, xml in inertials.items():
        inertia = ET.fromstring(xml).find('inertia')
        a, b, c, d, e, f = [float(inertia.get(k)) for k in ('ixx', 'iyy', 'izz', 'ixy', 'ixz', 'iyz')]
        if not all(math.isfinite(v) for v in (a, b, c, d, e, f)):
            raise ValueError(f'Nonfinite inertia: {link}')
        if min(a, b, c, a*b-d*d, a*b*c+2*d*e*f-a*f*f-b*e*e-c*d*d) <= 0:
            warnings.append(f'{link}: inertia is not positive definite')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.green-prep-', dir=destination.parent) as temp:
        stage = Path(temp) / 'asset'
        stage.mkdir()
        for name in ['green_open.urdf', *meshes]:
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, target)
            if sha(target) != before[name]:
                raise ValueError(f'Copy hash mismatch: {name}')
        output = stage / 'green_arena.urdf'
        tree.write(output, encoding='utf-8', xml_declaration=True)
        if semantic(ET.parse(output).getroot()) != semantic(expected):
            raise ValueError('Unexpected semantic model change')
        if inventory(source) != before:
            raise ValueError('Source changed during preparation')
        manifest = {
            'source_directory': str(source), 'source_files_sha256': before,
            'source_urdf_sha256': before['green_open.urdf'],
            'prepared_urdf_sha256': sha(output), 'mesh_sha256': meshes,
            'source_unchanged': True, 'root_link': 'root',
            'joint_names_and_types': {j.get('name'): j.get('type') for j in joints},
            'actuated_joint_names': [j.get('name') for j in joints if j.get('type') not in ('fixed', 'floating')],
            'link_inertials_xml': inertials, 'total_mass_kg': math.fsum(masses),
            'inertia_warnings': warnings, 'semantic_comparison_passed': True,
            'changes': ['mesh filenames resolved relative to copied asset',
                        'empty world link and identity world->root floating_base_joint removed; root remains free'],
            'preserved': ['all other XML semantics, including joints, mimic, inertials, visuals and collisions'],
        }
        (stage / 'provenance.json').write_text(json.dumps(manifest, indent=2) + '\n')
        publish(stage, destination)
    print(json.dumps({'prepared_urdf': str(destination / 'green_arena.urdf'),
                      'num_joints': len(joints), 'num_meshes': len(meshes)}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    prepare(args.source, args.destination)
