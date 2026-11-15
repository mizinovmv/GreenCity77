"""Read-only independent QA of existing issue25 native receipts; no simulator launch."""
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np

ROOT = Path('/home/mmv/isaac_lab_arena/issue25/runs')
def read(p):
    return json.loads(p.read_text())
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def check(condition, message):
    if not condition:
        raise AssertionError(message)

def reset_check(s, count):
    b, a = s['before'], s['after']
    check(set(b) == set(a), 'reset fields changed')
    for key in b:
        x, y = np.asarray(b[key]), np.asarray(a[key])
        check(x.shape == y.shape, key + ' shape')
        check(np.array_equal(x[1:], y[1:]) if x.ndim else np.array_equal(x, y), key + ' neighbors')
    check(len(b['counts']) == count and b['counts'][0] > 0 and a['counts'][0] == 0, 'selected reset no-op')
    check(not np.array_equal(b['root_pose_w'][0], a['root_pose_w'][0]), 'selected pose no-op')
    for key in ('actions', 'previous_actions', 'wbc_actions', 'wbc_last_obs', 'wbc_last_target'):
        check(np.count_nonzero(a[key][0]) == 0, key + ' selected not cleared')

def main():
    expected = read(Path(sys.argv[1]))
    report = {'method': 'independent raw trace/snapshot audit; does not call Builder seal or evidence helpers', 'runs': {}}
    for name, count in [('one-final', 1), ('two-final', 2), ('hundred-r2', 100)]:
        p = ROOT / name
        check((p / 'exit.status').read_text().strip() == '0', name + ' exit')
        mismatches = []
        for rel, digest in expected.items():
            if rel == 'configs/green_presentation.json':
                actual = p / 'profile.json'
            elif rel.startswith('scripts/'):
                actual = p / 'source' / Path(rel).name
            else:
                actual = p / 'source' / rel
            if sha(actual) != digest:
                mismatches.append(rel)
        check(not mismatches, name + ' source mismatch ' + str(mismatches))
        result, model = read(p / 'result.json'), read(p / 'native-model.json')
        check(len(model['body_names']) == 106 and len(model['joint_names']) == 53 and not model['is_fixed_base'], 'robot identity')
        check((model['dt'], model['decimation'], model['spacing_m']) == (.001, 20, 25.), 'timing/spacing')
        check(np.asarray(model['buffers']['body_mass']).shape == (count, 106), 'actual native batch')
        reset = read(p / 'selected-reset.json')
        reset_check(reset, count)
        controls = 0
        previous = first = None
        max_delta = 0.
        support = np.zeros(count, int)
        all_active = np.zeros(count, int)
        with (p / 'trace.jsonl').open() as stream:
            for line in stream:
                row = json.loads(line)
                controls += 1
                poses = np.asarray(row['root_pose'])
                check(poses.shape == (count, 7) and np.isfinite(poses).all(), 'trace batch/finite')
                check(row['control'] == row['clock'] == controls, 'control clock')
                check(row['episode_counts'] == [controls] * count, 'auto reset / inactive row')
                check(row['separation_substeps'] == controls * 20 and row['all_substeps_disjoint'], 'substeps')
                lower, upper = np.asarray(row['envelope_lower']), np.asarray(row['envelope_upper'])
                check(lower.shape == upper.shape == (count, 3), 'envelope count')
                for i in range(count):
                    for j in range(i):
                        check(np.any(lower[i] > upper[j]) or np.any(lower[j] > upper[i]), 'cross-env overlap')
                targets, actions = np.asarray(row['targets']), np.asarray(row['wbc_actions'])
                check(targets.shape == (count, 41) and actions.shape == (count, 25), 'control batch')
                check(np.isfinite(targets).all() and np.isfinite(actions).all(), 'invalid actions')
                all_active += np.any(np.abs(actions) > 1e-8, axis=1)
                force = np.asarray(row['feet_normal_N'])
                check(force.shape == (count, 2) and np.isfinite(force).all(), 'forces')
                support += force.max(1) > 5.
                if first is None:
                    first = poses.copy()
                if previous is not None:
                    max_delta = max(max_delta, float(np.linalg.norm(poses[:, :3] - previous[:, :3], axis=1).max()))
                for i, outcome in enumerate(row['outcomes']):
                    check(abs(outcome['displacement_m'] - (poses[i, 0] - first[i, 0])) < 1e-9, 'displacement mismatch')
                    check(outcome['finite'] and not outcome['fallen'], 'fall/nonfinite in retained trace')
                previous, last = poses.copy(), row
        check(result['controls'] == controls and np.all(all_active == controls), 'active controls')
        check(np.array_equal(support, result['physics_audit']['per_env_supported_controls']), 'support count')
        check(result['physics_audit']['substeps'] == controls * 20, 'actual-step audit')
        check(abs(result['simulation_seconds'] - controls * .02) < 1e-9, 'sim seconds')
        check(abs(result['env_controls_per_second'] - count * controls / result['wall_seconds']) < 1e-9, 'throughput')
        check(np.array_equal(result['final_root_pose'], previous), 'final pose')
        for i, outcome in enumerate(result['outcomes']):
            check(outcome['displacement_m'] == last['outcomes'][i]['displacement_m'], 'final outcomes')
            events = outcome['step_events']
            check([sum(e['foot'] == f for e in events) for f in (0, 1)] == outcome['steps'], 'gait event count')
            check(sum(a['foot'] != b['foot'] for a, b in zip(events, events[1:])) == outcome['alternations'], 'alternations')
            for event in events:
                check(event['landing_s'] - event['lift_s'] >= .066 - 1e-9 and event['clearance_m'] >= .015, 'invalid step')
        successes = sum(o['finite'] and not o['fallen'] and o['displacement_m'] >= 10 and o['min_height_m'] >= .8 and o['max_tilt_rad'] <= .35 and min(o['steps']) >= 2 and o['alternations'] >= 3 for o in result['outcomes'])
        check(result['successes'] == successes and result['success_rate'] == successes / count, 'honest rate')
        report['runs'][name] = dict(count=count, controls=controls, physical_substeps=20 * controls,
            sim_seconds=.02 * controls, successes=successes, support_controls_range=[int(support.min()), int(support.max())],
            displacement_range=[min(o['displacement_m'] for o in result['outcomes']), max(o['displacement_m'] for o in result['outcomes'])],
            maximum_root_control_displacement_m=max_delta, reset='selected changed; all neighbors exact',
            hashes={n: sha(p / n) for n in ('trace.jsonl', 'result.json', 'selected-reset.json', 'native-model.json', 'collision-envelopes.json')},
            wall_seconds=result['wall_seconds'], env_controls_per_second=result['env_controls_per_second'])
    p = ROOT / 'hundred-r2'
    model = read(p / 'native-model.json')
    urdf = ET.parse('/home/mmv/isaac_lab_arena/robot_assets/green/green_arena.urdf').getroot()
    links = {l.get('name'): l for l in urdf.findall('link')}
    mass_error = inertia_error = 0.
    for i, name in enumerate(model['body_names']):
        inertial = links[name].find('inertial')
        mass = float(inertial.find('mass').get('value'))
        d = {k: float(v) for k, v in inertial.find('inertia').attrib.items()}
        tensor = np.array([[d['ixx'],d['ixy'],d['ixz']],[d['ixy'],d['iyy'],d['iyz']],[d['ixz'],d['iyz'],d['izz']]])
        mass_error = max(mass_error, float(np.abs(np.asarray(model['buffers']['body_mass'])[:,i] - mass).max()))
        native = np.asarray(model['buffers']['body_inertia'])[:,i].reshape(-1,3,3)
        inertia_error = max(inertia_error, float(np.abs(np.linalg.eigvalsh(native) - np.linalg.eigvalsh(tensor)).max()))
    check(mass_error < 1e-5 and inertia_error < 1e-6, 'mass/inertia mismatch')
    report['mass_inertia'] = dict(bodies=10600, max_mass_error=mass_error, max_inertia_eigenvalue_error=inertia_error)
    # Negative data mutations: the independent reset check must reject no-op and neighbor changes.
    original = read(p / 'selected-reset.json')
    rejected = []
    for key in ['noop', 'root_pose_w', 'counts', 'actions', 'clock', 'wbc_last_obs']:
        mutant = json.loads(json.dumps(original))
        if key == 'noop':
            mutant['after'] = mutant['before']
        elif key == 'clock':
            mutant['after'][key] += 1
        else:
            data = np.asarray(mutant['after'][key])
            data[1] += 1
            mutant['after'][key] = data.tolist()
        try:
            reset_check(mutant, 100)
        except AssertionError:
            rejected.append(key)
    check(len(rejected) == 6, 'reset mutations survived')
    report['rejected_reset_mutations'] = rejected
    print(json.dumps(report, indent=2))

if __name__ == '__main__':
    main()
