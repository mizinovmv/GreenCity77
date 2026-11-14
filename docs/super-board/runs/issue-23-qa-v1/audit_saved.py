"""Independent CPU audit of immutable mlrig evidence; does not run simulation."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import struct
import subprocess

ROOT = Path('/home/mmv/isaac_lab_arena')
run = ROOT / 'issue23/runs/hero-r4'
base = ROOT / 'issue5/runs/original-wbc-proof-r69'
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):
    return json.loads(Path(p).read_text())
def bits(x):
    if isinstance(x, float):
        return struct.pack('>d', x)
    if isinstance(x, list):
        return [bits(v) for v in x]
    if isinstance(x, dict):
        return {k: bits(v) for k, v in x.items()}
    return x

assert (run / 'exit.status').read_text().strip() == '0'
assert all(not Path('/proc/' + (run / name).read_text().strip()).exists() for name in ('pid', 'native.pid'))
for p in (run / 'source/green_locomotion').glob('*.py'):
    assert sha(p) == sha(base / 'source/green_locomotion' / p.name), p
for line in (run / 'source.sha256').read_text().splitlines():
    digest, filename = line.split(None, 1)
    assert sha(filename.strip()) == digest, filename
frozen = ROOT / 'issue5/models/original-green-wbc-20261114'
for name, digest in read(run / 'wbc-provenance.json')['sha256'].items():
    assert sha(frozen / name) == digest, name
dep = ROOT / 'issue5/dependency-green-20261114T000149Z-100032'
spec = importlib.util.spec_from_file_location('qa_inputs', dep / 'green_arena/inputs.py')
inputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inputs)
inputs.load_inputs()  # verifies all audited input meshes, USD outputs and URDF pins
robot_provenance = read(ROOT / 'robot_assets/green/provenance.json')
original_robot = Path(robot_provenance['source_directory'])
for filename, digest in robot_provenance['source_files_sha256'].items():
    assert sha(original_robot / filename) == digest, filename
handoff = read(run / 'physics-handoff.json')
inputs.verify_hashes(handoff['executed_sha256'])
assert sha(handoff['physics_log']) == handoff['physics_log_sha256']
rows = [json.loads(s) for s in (run / 'wbc-trace.jsonl').read_text().splitlines()]
assert len(rows) == 350
with (base / 'wbc-trace.jsonl').open() as stream:
    for i, a in enumerate(rows):
        b = json.loads(next(stream))
        assert bits(a) == bits(b), (i, [k for k in a if bits(a[k]) != bits(b[k])])
        assert a['control'] == i + 1 and abs(a['time_s'] - (i + 1) * .02) < 1e-10
        assert a['live_seeds'] == [17, 43] and a['finite']
        assert a['stage'] == ('zero' if i < 100 else 'motion')
        assert all(not e['fallen'] and e['min_height_m'] >= .8 and e['max_tilt_rad'] <= .35 for e in a['episodes'])
        assert a['mimic_error'] < .05
        if i >= 15:
            assert all(max(forces) > 5 for forces in a['feet_normal_N'])
        if i < 100:
            assert all(math.dist(p[:2], start[:2]) < .15 for p, start in zip(a['root_pose'], rows[0]['root_pose']))
result = read(run / 'wbc-result.json')
baseline = read(base / 'wbc-result.json')
physical_fields = ['full_model', 'dt', 'decimation', 'physics_handoff', 'provenance', 'joint_names', 'leader_names', 'policy_to_native_names', 'drive_profile', 'native_joint_buffers', 'native_rotor_and_explicit_gains_verified', 'cooked_joint_frames', 'root_write_guards']
for key in physical_fields:
    assert result[key] == baseline[key], key
assert all(result['gates'].values()) and result['controls'] == 350 and result['execution_error'] is None
audit = read(run / 'configuration-audit.json')
for key in ('seed', 'sim', 'scene', 'actions', 'terminations', 'events'):
    assert key in audit['before']
from_source = run / 'source/green_presentation/profile.py'
spec = importlib.util.spec_from_file_location('qa_profile', from_source)
profile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profile)
changes = profile.changed_paths(audit['before'], audit['after'])
assert changes == audit['changed_paths']
assert all(p.startswith(('scene.sky_light', 'scene.presentation_light_', 'scene.presentation_background_', 'scene.ground.spawn.visual_material', 'sim.visualizer_cfgs', 'video_recorders')) for p in changes)
for p in run.glob('background-*.json'):
    background = read(p)
    assert background['active_physics'] == [] and background['bounds_world'][0][1] > 2.2
    assert sha(background['source']) == '7956014afcc1746716a19a233fc14ba3af04fd71b1785da899b85bf55d045347'
runtime = ROOT / 'runtime/IsaacLab-Arena-main'
lab = runtime / 'submodules/IsaacLab'
revisions = dict(line.split('=', 1) for line in (runtime / 'SOURCE_REVISIONS').read_text().splitlines())
assert revisions['ARENA'] == '12dd2bd73077ac3dd842202c74b152596a806014'
assert revisions['ISAACLAB'] == 'e3f7d9ff1f5d7f8280de3ece9000b7117f66bcf4'
checked = 0
for line in (runtime / 'SOURCE_SHA256SUMS').read_text().splitlines():
    digest, filename = line.split(None, 1)
    p = runtime / filename.strip()
    # Generated runtime files are outside this immutable source manifest.
    assert sha(p) == digest, p
    checked += 1
assert (lab / 'VERSION').read_text().strip() == '3.0.0'
import importlib.metadata
assert importlib.metadata.version('isaaclab') == '28.0.0'
assert importlib.metadata.version('isaacsim') == '6.2.0.0'
print(json.dumps({'verdict': 'PASS', 'controls': len(rows), 'all_trace_fields_bitwise_equal': True,
    'physical_fields_equal': physical_fields, 'changes': changes,
    'displacement_m': [e['displacement_m'] for e in result['results']],
    'source_model_asset_pins': 'verified actual bytes',
    'evidence_sha256': {str(p): sha(p) for p in [run/'wbc-trace.jsonl', base/'wbc-trace.jsonl', run/'wbc-result.json', run/'configuration-audit.json']},
    'runtime': {'arena': revisions['ARENA'], 'lab': revisions['ISAACLAB'], 'manifest_files_checked': checked, 'VERSION': '3.0.0', 'package': '28.0.0', 'sim': '6.2.0.0'}}, indent=2))
