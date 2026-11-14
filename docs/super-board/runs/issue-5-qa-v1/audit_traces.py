"""Independent retained-native-trace audit; raw simulation artifacts stay outside Git.

Usage: python3 docs/super-board/runs/issue-5-qa-v1/audit_traces.py EXTERNAL_ROOT
EXTERNAL_ROOT contains r69/ and r70/ wbc-result.json, wbc-trace.jsonl, source.sha256.
"""
import hashlib
import json
from pathlib import Path
import re
import sys

PINS = {
    'r69': ('f20bdba26f7004499a888d8a3dacefc5d61d546aaae7e2a4ac3cfe027252022d',
            'e4b03fc7f123ea00968c81cd7fcd2fb6d3e6d752c37b8cb0047517f9fdffdcc9'),
    'r70': ('be733a9d376b81a51c9f1e595b71abd00c6acc4b1afefb72a9b052e97081e53a',
            '81023e3bbf07b7b75201fec1e57bae3289be1702717cb16bbe4cd1171558273c'),
}


def audit(root):
    interface_file = root / 'green_full.interface.json'
    assert hashlib.sha256(interface_file.read_bytes()).hexdigest() == 'f2dcea5cc3b6fa0bebb1b55b84bcb2de72d58ce4f2508360b2083db3de036568'
    def find_motor(value):
        if isinstance(value, dict):
            if isinstance(value.get('armature'), dict) and value['armature']:
                return value
            for item in value.values():
                found = find_motor(item)
                if found is not None:
                    return found
        return None
    motor = find_motor(json.loads(interface_file.read_text()))
    assert motor is not None
    out = {}
    for name, (result_sha, trace_sha) in PINS.items():
        folder = root / name
        for file, pin in [('wbc-result.json', result_sha), ('wbc-trace.jsonl', trace_sha)]:
            assert hashlib.sha256((folder / file).read_bytes()).hexdigest() == pin, file
        result = json.loads((folder / 'wbc-result.json').read_text())
        rows = [json.loads(s) for s in (folder / 'wbc-trace.jsonl').read_text().splitlines()]
        assert len(rows) == result['controls']
        assert all(r['control'] == i + 1 and abs(r['time_s'] - (i + 1) * .02) < 1e-6
                   and r['finite'] for i, r in enumerate(rows))
        assert result['full_model'] == [106, 53, 41]
        assert len(result['joint_names']) == 53 and len(result['leader_names']) == 41
        assert len(result['cooked_joint_frames']) == 105
        assert all(result['gates'].values()) and result['native_rotor_and_explicit_gains_verified']
        profile = result['drive_profile']['green_wbc']
        for native in result['leader_names']:
            old = next((p for p, n in result['policy_to_native_names'].items() if n == native), native)
            old = old.replace('wrist_pitch', 'wrist_crank')
            ratio = (.957 if '_u_' in old else .826) if 'ankle' in old else 1.
            for field, source_field, scale in [
                ('joint_effort_limit', 'effort_limit', 2 * ratio if 'ankle' in old else 1.),
                ('joint_velocity_limit', 'velocity_limit', 1 / ratio),
                ('armature', 'armature', 2 * ratio**2 if 'ankle' in old else 1.),
            ]:
                values = [v for pattern, v in motor[source_field].items() if re.fullmatch(pattern, old)]
                assert len(values) == 1, old
                expected = values[0] * scale
                assert abs(profile[field][native] - expected) < 1e-6
                buf = {'joint_effort_limit': 'joint_effort_limits', 'joint_velocity_limit': 'joint_vel_limits',
                       'armature': 'joint_armature'}[field]
                for row in result['native_joint_buffers'][buf]:
                    assert abs(row[result['joint_names'].index(native)] - expected) < 1e-5
        matches, differences = [], []
        for line in (folder / 'source.sha256').read_text().splitlines():
            sha, path = line.split(None, 1)
            if '/source/' not in path:
                continue
            rel = path.split('/source/')[1]
            if rel == 'run_green_wbc.sh':
                rel = 'scripts/' + rel
            actual = hashlib.sha256(Path(rel).read_bytes()).hexdigest()
            (matches if actual == sha else differences).append(rel)
        assert differences == (['green_locomotion/probe_wbc.py'] if name == 'r69' else [])
        seeds = [17, 43] if name == 'r69' else [91]
        episodes = []
        for env, seed in enumerate(seeds):
            episode = rows[-1]['episodes'][env]
            assert all(r['live_seeds'][env] == seed for r in rows)
            assert all(abs(r['episodes'][env]['elapsed_s'] - r['time_s']) < 1e-6 for r in rows)
            assert episode['walking_success'] and not episode['fallen'] and episode['finite']
            assert episode['displacement_m'] >= 10
            assert abs(rows[-1]['root_pose'][env][0] - episode['start_x'] - episode['displacement_m']) < 1e-6
            max_jump = max(abs(b['root_pose'][env][0] - a['root_pose'][env][0])
                           for a, b in zip(rows, rows[1:]))
            assert max_jump < .04  # continuity witness; source audit establishes write ownership
            events = episode['step_events']
            assert len(events) == sum(episode['steps'])
            landing_feet = []
            for event in events:
                foot = event['foot']
                lift = round(event['lift_s'] / .02) - 1
                landing = round(event['landing_s'] / .02) - 1
                assert event['clearance_m'] >= .015
                assert (landing - lift) * .02 >= .066
                assert rows[landing]['feet_normal_N'][env][foot] > 5
                assert all(r['feet_normal_N'][env][foot] <= 5 for r in rows[lift:landing])
                ground = min(r['feet_pose'][env][foot][2] for r in rows[:lift + 1]
                             if r['feet_normal_N'][env][foot] > 5)
                measured_clearance = max(r['feet_pose'][env][foot][2] - ground for r in rows[lift:landing])
                assert measured_clearance >= .015
                assert all(r['root_pose'][env][2] >= .8 for r in rows[lift:landing + 1])
                landing_feet.append(foot)
            assert sum(a != b for a, b in zip(landing_feet, landing_feet[1:])) == episode['alternations']
            crossing = next(i for i, r in enumerate(rows) if r['episodes'][env]['walking_success'])
            hand_end = crossing + 75
            initial, final = rows[crossing], rows[hand_end]
            deltas, errors = [], []
            for joint in ('left_shoulder_pitch_joint', 'left_wrist_pitch_joint'):
                ji, ai = result['joint_names'].index(joint), result['leader_names'].index(joint)
                delta = final['q'][env][ji] - initial['q'][env][ji]
                error = final['q'][env][ji] - final['targets'][env][ai]
                assert abs(delta) > .01 and abs(error) < .05
                deltas.append(delta)
                errors.append(error)
            episodes.append(dict(seed=seed, crossing_s=rows[crossing]['time_s'],
                final_dx_m=episode['displacement_m'], steps=episode['steps'], alternations=episode['alternations'],
                min_clearance_m=min(e['clearance_m'] for e in events),
                min_unload_s=min(e['landing_s']-e['lift_s'] for e in events),
                first_lift_s=events[0]['lift_s'], last_landing_s=events[-1]['landing_s'],
                min_height_m=episode['min_height_m'], max_tilt_rad=episode['max_tilt_rad'],
                max_root_sample_dx_m=max_jump, handoff_delta_rad=deltas, handoff_error_rad=errors))
        if name == 'r70':
            reset = result['native_selected_reset']
            assert reset['reset_env'] == 0 and reset['survivor_env'] == 1 and reset['new_seed'] == 17
            assert reset['controller_exactly_unchanged'] and all(v == 0 for v in reset['survivor_max_errors'].values())
            assert result['walking_acceptance'] and result['execution_error'] is None
        else:
            assert not result['walking_acceptance'] and 'physical handoff' in result['execution_error']
        out[name] = dict(controls=len(rows), matched_runtime_files=len(matches),
                         changed_runtime_files=differences, peak_mimic_rad=result['peak_mimic_rad'],
                         episodes=episodes, native_selected_reset=result.get('native_selected_reset'))
    return out


if __name__ == '__main__':
    print(json.dumps(audit(Path(sys.argv[1])), indent=2))
