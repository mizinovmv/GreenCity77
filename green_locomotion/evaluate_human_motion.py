"""Compare measured world-link motion to held-out human recordings by task and gait phase."""

import argparse
import json
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from .human_motion import anatomy, joint_ids
from .train_human_motion import DT, HOLDOUT, VERIFICATION, RESERVED, mirror


def signature(q, stride, mode):
    # Circular angular differences keep upper arm crossings at +/-pi continuous.
    q = np.unwrap(q, axis=0)
    vel = gaussian_filter1d(q, 1.0, axis=0, order=1, mode='nearest') / DT
    if mode in ('walk', 'run'):
        x = stride[:, 0]
        dx = gaussian_filter1d(x, 1.0, order=1) / DT
        phase = np.arctan2(-dx / (np.std(dx) + 1e-6), (x - np.mean(x)) / (np.std(x) + 1e-6))
        centers = np.linspace(-np.pi, np.pi, 17)[:-1]
        distances = np.abs(np.angle(np.exp(1j * (phase[:, None] - centers))))
    else:
        distances = np.abs(np.linspace(0, 1, len(q))[:, None] - np.linspace(0, 1, 16))
    picks = np.argsort(distances, axis=0)[: max(2, int(len(q) / 12))].T
    pose = np.angle(np.exp(1j * q[picks]).mean(axis=1))
    return pose, np.median(vel[picks], axis=1), np.abs(vel).mean(axis=0)


def compare(a, b):
    pose = np.angle(np.exp(1j * (a[0] - b[0])))
    motion = a[1] - b[1]
    return np.degrees(np.array([np.abs(pose).mean(), np.abs(motion).mean(), np.abs(a[2] - b[2]).mean()]))


METRICS = ("angle_mae_deg", "angular_velocity_mae_deg_s", "mean_angular_speed_mae_deg_s")


def human_variation(signatures):
    """Score each recording against the other recordings in the same activity."""
    if len(signatures) < 2:
        return None
    distances = [
        np.mean([compare(row, other) for j, other in enumerate(signatures) if i != j], axis=0)
        for i, row in enumerate(signatures)
    ]
    return dict(recordings=len(signatures), p90=dict(zip(METRICS, np.percentile(distances, 90, axis=0))))


def reference_signatures(refs, split):
    tables = {}
    manifests = {"heldout": HOLDOUT, "verification": VERIFICATION, "reserved": RESERVED}
    partitions = ("heldout", "verification") if split == "pooled" else (split,)
    paths = [
        refs / f"{partition}-{mode}-{take}.npz"
        for partition in partitions
        for mode, takes in manifests[partition].items()
        for take in takes.split()
    ]
    for f in sorted(paths):
        _, mode, _ = f.stem.split('-')
        with np.load(f) as d:
            tables.setdefault(mode, []).append(signature(d['q'], d['stride'], mode))
    return tables


def evaluate(root, refs, split="heldout"):
    tables = reference_signatures(refs, split)
    variation = {mode: human_variation(rows) for mode, rows in tables.items()}
    human = {
        m: np.mean([compare(a, b) for i, a in enumerate(rows) for b in rows[:i]], axis=0).tolist()
        for m, rows in tables.items()
        if len(rows) > 1
    }
    fleet = json.loads((root / 'fleet-result.json').read_text())
    with np.load(root / 'physics-observations.npz') as recording:
        ids = joint_ids(recording['body_names'].tolist())
        dt, first = float(recording['frame_period_s']), float(recording['first_sample_s'])
        if not np.isclose(dt, DT):
            raise ValueError('Expected 50 Hz physical observations')
        routes = recording['route_names'].tolist()
        poses = gaussian_filter1d(recording['body_poses'][:, :, ids, :3], 1.0, axis=0, mode='nearest')
    if not len(poses) or len(routes) != len(fleet['missions']) or len(routes) != poses.shape[1]:
        raise ValueError('Expected recorded poses for each mission')
    ts = first + dt * np.arange(len(poses))
    rest_samples = round(2.5 / DT)
    scores = []
    expected = set()
    turns = (fleet.get('conversation') or {}).get('turns', ())
    for idx, row in enumerate(fleet['missions']):
        name = row['route']
        if routes[idx] != name:
            raise ValueError('Pose route order mismatch')
        kinds = {'run' if 'running' in row else 'walk', 'rest'}
        if 'ball' in row:
            kinds.add('kick')
        if 'harbor_signal' in row:
            kinds.add('signal')
        if any(t['route'] == name for t in turns):
            kinds.add('speak')
        expected.update((name, kind) for kind in kinds if kind in tables)
        gait = row.get('running', row.get('walking', {}))
        windows = []
        if gait.get('window_s'):
            windows.append(('run' if 'running' in row else 'walk', *gait['window_s'], False))
        if 'ball' in row and row['ball'].get('first_contact_s') is not None:
            t = row['ball']['first_contact_s']
            windows.append(('kick', t - 0.60, t + 0.56, row['ball'].get('striking_foot') == 'right'))
        if 'harbor_signal' in row and row['harbor_signal']['start_s'] is not None:
            s = row['harbor_signal']
            windows.append(('signal', s['start_s'], s['start_s'] + s['duration_s'], False))
        for i, turn in enumerate(turns):
            if turn['route'] == name and turn['start_s'] is not None:
                windows.append(('speak', turn['start_s'], turn['start_s'] + turn['duration_s'], i == 1))
        if 'rest' in tables and len(poses) >= rest_samples:
            windows.append(('rest', ts[-rest_samples], ts[-1] + dt, False))
        for mode, start, end, flip in windows:
            if mode not in tables or start < ts[0] - dt - 1e-8 or end > ts[-1] + dt + 1e-8:
                continue
            if mode == 'rest':
                p = poses[-rest_samples:, idx]
            else:
                p = poses[(ts >= start) & (ts < end), idx]
            if len(p) < 10:
                continue
            q, stride, _ = anatomy(p)
            if flip:
                q, stride = mirror(q, stride)
            sig = signature(q, stride, mode)
            angles, velocity, rate = np.mean([compare(sig, h) for h in tables[mode]], axis=0)
            scores.append(
                dict(
                    route=name,
                    mode=mode,
                    window_s=[float(start), float(end)],
                    samples=len(p),
                    mission_success=bool(row['success']),
                    angle_mae_deg=round(angles, 3),
                    angular_velocity_mae_deg_s=round(velocity, 3),
                    mean_angular_speed_mae_deg_s=round(rate, 3),
                )
            )
            if mode == 'kick':
                scores[-1]['striking_foot'] = row['ball'].get('striking_foot')
    for row in scores:
        band = variation[row['mode']]
        if band is not None and (row['mode'] != 'kick' or row.get('striking_foot') in ('left', 'right')):
            row['within_human_p90'] = all(row[k] <= band['p90'][k] for k in METRICS)
    return dict(
        successful=fleet['successful'],
        scores=scores,
        human_pair_mean=human,
        human_variation=variation,
        missing_windows=sorted(expected - {(r['route'], r['mode']) for r in scores}),
        reference_split=split,
        checkpoint_sha256=fleet.get('checkpoint_sha256'),
        observations_sha256=fleet.get('observations_sha256'),
    )


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('take', type=Path)
    ap.add_argument('references', type=Path)
    ap.add_argument(
        '--split', choices=('heldout', 'verification', 'pooled', 'reserved'), default='heldout'
    )
    a = ap.parse_args()
    print(json.dumps(evaluate(a.take, a.references, a.split), indent=2))
