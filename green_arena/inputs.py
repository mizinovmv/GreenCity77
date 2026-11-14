"""Immutable audited-v6 handoff. No asset generation or runtime dependencies."""
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ARTIFACT = Path('/home/mmv/isaac_lab_arena/issue14/audited-v6')
USD = ARTIFACT / 'green_arena/green_arena.usda'
URDF = Path('/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf')
REPORT_SHA = '88c43ea6434dd6b9f38616a603a62c25375a22d4ed17f3b3ce1023494ebd2e59'
PINS = {str(ARTIFACT / 'conversion.json'): REPORT_SHA,
        str(USD): 'a51a429fe3d2f8cb809421302d2db1b97485c5578906cf6d86038cb8531b4c88',
        str(URDF): 'f7a8e1b4b0c7dfaca6553fc3051f92fef4f5a258c4381cca0438d1603c1086f2'}


def verify_hashes(hashes):
    for filename, expected in hashes.items():
        if hashlib.sha256(Path(filename).read_bytes()).hexdigest() != expected:
            raise ValueError(f'Asset hash mismatch: {filename}')


def load_inputs():
    verify_hashes(PINS)
    if (ARTIFACT / 'audit.pass').read_text().strip() != REPORT_SHA:
        raise ValueError('audit.pass does not match pinned report')
    report = json.loads((ARTIFACT / 'conversion.json').read_text())
    verify_hashes(report['input_sha256'])
    verify_hashes({str(ARTIFACT / p): sha for p, sha in report['output_sha256'].items()})
    print('PINNED_INPUTS_VERIFIED', json.dumps(PINS), flush=True)
    return ET.parse(URDF).getroot()


def initial_positions(root):
    joints = {j.attrib['name']: j for j in root.findall('joint') if j.attrib['type'] != 'fixed'}
    limits = {n: (float(j.find('limit').get('lower')), float(j.find('limit').get('upper')))
              for n, j in joints.items()}
    for j in joints.values():
        m = j.find('mimic')
        if m is not None:
            a, b = float(m.get('multiplier', 1)), float(m.get('offset', 0))
            lo, hi = sorted(( (limits[j.attrib['name']][0] - b) / a,
                              (limits[j.attrib['name']][1] - b) / a ))
            old = limits[m.get('joint')]
            limits[m.get('joint')] = (max(old[0], lo), min(old[1], hi))
    if any(lo > hi for lo, hi in limits.values()):
        raise ValueError('Incompatible mimic limits')
    pose = {n: max(lo, min(0., hi)) for n, (lo, hi) in limits.items()}
    for n, j in joints.items():
        m = j.find('mimic')
        if m is not None:
            pose[n] = float(m.get('multiplier', 1)) * pose[m.get('joint')] + float(m.get('offset', 0))
    return pose


def physx_mimic_coefficients(scale, offset_degrees):
    """Newton and PhysX angular offsets both use degrees; equation signs differ."""
    return -float(scale), -float(offset_degrees)
