"""Independent issue19 evidence audit. Run with stdlib Python on mlrig, not Kit."""
import ast
import collections
import hashlib
import json
import math
from pathlib import Path
import sys


def sha(path):
    return hashlib.file_digest(Path(path).open('rb'), 'sha256').hexdigest()


def audit(run, expected):
    run = Path(run)
    out = run / 'output'
    read = lambda name: json.loads((out / name).read_text())
    assert (run / 'run.exit').read_text().strip() == '0'
    manifest, parameters = read('candidate.json'), read('parameters.json')
    result, rows = read('result.json'), read('steps.json')
    assert result['passed'] and not result['full_task_success']
    assert result['independent_review'] is False
    assert manifest['independent_review'] is False
    assert manifest['status'] == 'EXPLICIT_CANDIDATE_SELF_AUDIT_ONLY'
    assert manifest['unsupported'] == ['arbitrary Python/C++ plugins', 'new native handles outside owned guard']
    for rel, digest in expected['owned'].items():
        assert sha(run / 'source' / rel) == digest, rel
    for rel, digest in expected['adapter_files'].items():
        assert sha(Path('/home/mmv/isaac_lab_arena/issue4/r12/source') / rel) == digest, rel
    for path, digest in manifest['source_sha256'].items():
        assert sha(path) == digest, path
    assert parameters['dt'] == .001 and parameters['decimation'] == 33
    assert parameters['solver'] == [32, 4] and parameters['seed'] == 19
    inv = manifest['inventory']
    assert len(inv['native_maps']['robot']['bodies']) == 106
    assert len(inv['native_maps']['robot']['joints']) == 53
    assert len(parameters['joint_names']) == inv['action_dim'] == 41
    assert len(inv['native_maps']['combination_pliers']['bodies']) == 2
    assert len(inv['native_maps']['combination_pliers']['joints']) == 1
    assert inv['step_dt'] == .033 and not inv['grippers']
    assert inv['extensions'] and inv['callbacks'] and inv['guard_entrypoints']
    assert inv['controller_entrypoints']['methods']['targets']['bytecode_sha256']
    assert manifest['simulation_parameters']['hand_contact_stiffness'] == 0
    rotor = read('rotor-assumption.json')
    assert rotor['scale'] == 4 and not rotor['hardware_identified'] and not rotor['body_inertias_changed']
    assert len(rotor['joint_armature_kg_m2']) == 24
    drive_audit = read('drive-audit.json')
    public_names = drive_audit['public_joints']
    observed = drive_audit['native_in_public_order']
    for name, values in parameters['drives_effort_speed_kp_kd'].items():
        index = public_names.index(name)
        for getter, expected_value in zip(('get_dof_max_forces', 'get_dof_max_velocities', 'get_dof_stiffnesses', 'get_dof_dampings'), values):
            assert all(math.isclose(v[index], expected_value, rel_tol=1e-5, abs_tol=1e-7) for v in observed[getter]), (name, getter)
    for name, value in rotor['joint_armature_kg_m2'].items():
        index = public_names.index(name)
        assert all(math.isclose(v[index], value, rel_tol=1e-5) for v in observed['get_dof_armatures'])
    maps, cooked = read('collision-map.json'), read('cooked-colliders.json')
    coverage = {}
    for i in range(2):
        actors = inv['hand_actors'][str(i)]
        assert len(actors) == 38
        authored = {c for actor in actors for c in maps[actor]['colliders']}
        assert len(authored) == 26
        if i == 0:
            assert authored == {p for p in cooked if '/Robot/' in p}
        assert all(len(r['points_body_m']) >= 8 for p, r in cooked.items() if '/Robot/' in p)
        coverage[i] = dict(actors=38, colliders=26)
    assert len(rows) == result['steps'] and [r['step'] for r in rows] == list(range(len(rows)))
    assert len({json.dumps(r['root']) for r in rows}) > 1  # freely moving base, never fixed animation
    packages = list(inv['tool_actors']['0'])
    selected = next(p for p in packages if ('pliers' if result['tool'] == 'combination_pliers' else 'Mallet') in p)
    raw_forces = [collections.defaultdict(float), collections.defaultdict(float)]
    substeps = collections.defaultdict(list)
    bench_max = 0.
    for line in (out / 'substeps.jsonl').open():
        record = json.loads(line)
        step = record['step']
        if record['kind'] == 'substep':
            assert len(record['joint_velocity']) == 2
            assert all(len(q) == 53 and all(math.isfinite(v) for v in q) for q in record['joint_velocity'])
            substeps[step].append(record['substep'])
        else:
            for event in record['events']:
                pair = {event['actor0'], event['actor1']}
                points = record['points'][event['offset']:event['offset'] + event['count']]
                assert len(points) == event['count']
                impulse = max((math.hypot(*p['impulse']) for p in points), default=0.)
                if any('/Robot/' in a for a in pair) and any('/workbench/' in a for a in pair):
                    bench_max = max(bench_max, impulse)
                for i in range(2):
                    if pair & set(inv['hand_actors'][str(i)]) and pair & set(inv['tool_actors'][str(i)][selected]):
                        raw_forces[i][step] = max(raw_forces[i][step], impulse)
    assert bench_max <= 1e-8
    assert set(substeps) == set(range(len(rows)))
    assert all(values == list(range(1, 34)) for values in substeps.values())
    per_env = []
    for i in range(2):
        forces, trailing, gaps = [], 0, []
        for row in rows:
            assert row['finite'] and row['upright'][i] and row['no_robot_support'][i]
            assert not row['violations'][i]
            d, e = row['contacts'][i], row['evidence'][i]
            assert d['substeps'] == 33 and not d['errors'] and not d['known_grippers']
            assert e['forbidden_motion'] is False
            assert all(type(v) is bool for v in e['released'].values())
            assert math.isclose(row['time'], (row['step'] + 1) * inv['step_dt'], abs_tol=1e-10)
            if raw_forces[i][row['step']] > 1e-8:
                assert row['approach_started'] and row['transmitted_contact'][i][selected]
                assert e['released'][selected] is False and d['hand_tool_contact'][selected]
                forces.append(row['step'])
            if e['released'][selected]:
                assert not d['hand_tool_contact'][selected]
                tool, hands = row['geometry'][selected][i], row['geometry']['hands'][i]
                # Independently check every visual AND native hand bound in the combined crate frame.
                assert len(hands['link_bounds_C']) >= 26
                for low, high in hands['link_bounds_C']:
                    assert any(tool['min_C'][k] - high[k] > .005 or low[k] - tool['max_C'][k] > .005 for k in range(3))
                gaps.append(row['geometry_gap_m'][i][selected])
                trailing += 1
            else:
                trailing = 0
        assert forces and trailing * inv['step_dt'] >= .5
        per_env.append(dict(env=i, force_steps=forces, peak_impulse=max(raw_forces[i].values()),
                            release_tail_windows=trailing, release_seconds=trailing * inv['step_dt'], min_released_gap=min(gaps)))
    injections = read('injections.json')
    assert injections['denied'] == ['native_write_denied'] * 2
    for k in ('attachment_invalidated', 'stage_pose_motion_invalidated', 'unknown_callback_invalidated',
              'controller_entrypoint_replacement_invalidated', 'clean_baselines', 'reset_isolation', 'repeated_reports'):
        assert injections[k] is True
    render = None
    if (out / 'capture-result.json').exists():
        capture = read('capture-result.json')
        maximum = 0.
        max_rotation_error = 0.
        for row in rows[40:]:
            assert len(row['render_pose_audit']) == 10
            for pose in row['render_pose_audit'].values():
                error = math.dist(pose['physics_link_pose_W'][:3], pose['render_position_W'])
                assert error < 1e-4
                maximum = max(maximum, error)
                x, y, z, w = pose['physics_link_pose_W'][3:]
                norm = math.sqrt(x*x+y*y+z*z+w*w)
                x, y, z, w = (v / norm for v in (x, y, z, w))
                # USD stores row-vector matrices, transposed relative to active column rotation.
                rotation = [[1-2*(y*y+z*z), 2*(x*y+z*w), 2*(x*z-y*w)],
                            [2*(x*y-z*w), 1-2*(x*x+z*z), 2*(y*z+x*w)],
                            [2*(x*z+y*w), 2*(y*z-x*w), 1-2*(x*x+y*y)]]
                matrix = ast.literal_eval('(' + pose['render_world_matrix'].split('(', 1)[1])
                rotation_error = max(abs(matrix[4*i+j]-rotation[i][j]) for i in range(3) for j in range(3))
                assert rotation_error < 1e-5
                max_rotation_error = max(max_rotation_error, rotation_error)
        for frame in capture['frames']:
            assert sha(out / frame['path']) == frame['sha256']
            row = rows[frame['step']]
            if frame['path'].startswith('contact'):
                assert row['transmitted_contact'][0][selected]
            else:
                assert row['evidence'][0]['released'][selected] is True
        for clip, digest in capture['clips'].items():
            assert sha(out / clip) == digest
        render = dict(frames=len(rows) - 40, audited_bodies=10, max_position_error_m=maximum, max_rotation_element_error=max_rotation_error, capture=capture)
    return dict(run=str(run), head=expected['head'], passed=True, controls=len(rows),
                substeps=sum(map(len, substeps.values())), source_files_matched=len(expected['owned']),
                adapter_files_matched=len(expected['adapter_files']), manifest_sources_matched=len(manifest['source_sha256']),
                coverage=coverage, per_env=per_env, robot_bench_max_impulse=bench_max,
                baseline_decode_errors=0, postrollout_injection_errors=result['errors'], render=render,
                hashes={n: sha(out / n) for n in ('result.json', 'steps.json', 'substeps.jsonl', 'candidate.json', 'injections.json')})


if __name__ == '__main__':
    expected = json.loads(Path(sys.argv[1]).read_text())
    print(json.dumps([audit(run, expected) for run in sys.argv[2:]], indent=2))
