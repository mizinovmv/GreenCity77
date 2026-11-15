"""Read-only control-sample triage; never a controller or physics acceptance gate."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def _finite(value):
    if isinstance(value, dict):
        return all(_finite(v) for v in value.values())
    if isinstance(value, list):
        return all(_finite(v) for v in value)
    return not isinstance(value, (int, float)) or math.isfinite(value)


def analyze(rows, mapping, speed_limits):
    """Locate excursions and age restarts using explicit joint-order comparison limits.

    Limits are supplied evidence, not inferred native readback. Missing substeps,
    contact impulses and solver state cannot be reconstructed from these samples.
    """
    names = mapping['joint_names']
    if (not rows or len(set(names)) != len(names) or len(speed_limits) != len(names)
            or not all(math.isfinite(v) and v > 0 for v in speed_limits)):
        raise ValueError('Nonempty trace, unique joint names and positive finite limits required')
    count = len(rows[0]['age'])
    if count == 0:
        raise ValueError('Empty environment batch')
    previous = -1
    for row in rows:
        if not _finite(row) or row['control'] <= previous:
            raise ValueError('Nonfinite data or non-increasing controls')
        previous = row['control']
        if any(len(row[k]) != count for k in ('age', 'fall', 'q', 'dq')):
            raise ValueError('Environment batch shape changed')
        if any(len(v) != len(names) for k in ('q', 'dq') for v in row[k]):
            raise ValueError('Joint shape differs from mapping')

    def sample(index, env):
        if not 0 <= index < len(rows):
            return None
        row = rows[index]
        result = {k: row[k] for k in ('control', 'phase')}
        for key in ('age', 'fall', 'root', 'gravity', 'q', 'dq', 'torque',
                    'contact_force', 'action', 'command'):
            if key in row:
                if len(row[key]) != count:
                    raise ValueError('Context batch shape differs from state')
                result[key] = row[key][env]
        return result

    report = dict(controls=len(rows), environments=count, speed_events=[], age_restarts=[],
                  mimic_peak=None, final_samples=[sample(len(rows)-1, e) for e in range(count)],
                  substep_order_available=False,
                  scope='Control samples only; event coincidence does not establish cause')
    for index, row in enumerate(rows):
        for env in range(count):
            if index and row['age'][env] <= rows[index-1]['age'][env]:
                report['age_restarts'].append(dict(env=env, control=row['control'],
                    previous_age=rows[index-1]['age'][env], age=row['age'][env]))
            for joint, velocity in enumerate(row['dq'][env]):
                if abs(velocity) > speed_limits[joint] + .001:
                    report['speed_events'].append(dict(env=env, joint=names[joint],
                        control=row['control'], velocity=velocity, comparison_limit=speed_limits[joint],
                        before=sample(index-1, env), sample=sample(index, env), after=sample(index+1, env)))
            for follower, leader, gearing, offset in mapping['mimics']:
                error = abs(row['q'][env][follower] - gearing*row['q'][env][leader] - offset)
                if report['mimic_peak'] is None or error > report['mimic_peak']['error_rad']:
                    report['mimic_peak'] = dict(env=env, control=row['control'],
                        follower=names[follower], leader=names[leader], error_rad=error)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--trace', type=Path, required=True)
    parser.add_argument('--mapping', type=Path, required=True)
    parser.add_argument('--limits', type=Path, required=True, help='JSON list in mappings joint order')
    args = parser.parse_args()
    inputs = {key: path.read_bytes() for key, path in vars(args).items()}
    report = analyze([json.loads(line) for line in inputs['trace'].splitlines()],
                     json.loads(inputs['mapping']), json.loads(inputs['limits']))
    report['input_sha256'] = {key: hashlib.sha256(value).hexdigest() for key, value in inputs.items()}
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
