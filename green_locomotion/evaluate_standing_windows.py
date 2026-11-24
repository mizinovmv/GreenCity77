"""Compare 2.5-second standing windows using equal weight per human recording."""

import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

from .evaluate_human_motion import METRICS, compare, signature
from .human_motion import anatomy, joint_ids
from .train_human_motion import DT


def recording_windows(q, stride, size):
    if size < 10 or len(q) != len(stride) or len(q) < size:
        raise ValueError('Standing comparison requires at least one complete window')
    return [
        signature(q[i : i + size], stride[i : i + size], 'rest')
        for i in range(0, len(q) - size + 1, size)
    ]


def distances(sample, recordings):
    per_recording = [
        np.mean([compare(sample, h) for h in recording], axis=0) for recording in recordings
    ]
    return np.mean(per_recording, axis=0)


def evaluate(take, references):
    size = round(2.5 / DT)
    if len(references) < 2 or len(set(references)) != len(references):
        raise ValueError('Supply distinct human recordings for cross-recording calibration')
    recordings, counts = [], {}
    for path in references:
        with np.load(path) as ref:
            windows = recording_windows(ref['q'], ref['stride'], size)
        recordings.append(windows)
        counts[path.stem] = len(windows)
    human = []
    for i, recording in enumerate(recordings):
        other = recordings[:i] + recordings[i + 1 :]
        human.append(np.array([distances(s, other) for s in recording]))
    # Every person has the same weight in the empirical reference distribution.
    pooled = np.concatenate(human)
    weights = np.concatenate([np.full(len(xs), 1 / (len(xs) * len(human))) for xs in human])
    limits = np.empty(len(METRICS))
    for axis in range(len(METRICS)):
        order = pooled[:, axis].argsort()
        index = np.searchsorted(np.cumsum(weights[order]), 0.90)
        limits[axis] = pooled[order[index], axis]
    with np.load(take / 'physics-observations.npz') as data:
        if not np.isclose(data['frame_period_s'], DT):
            raise ValueError('Expected 50 Hz physical observations')
        ids = joint_ids(data['body_names'].tolist())
        routes = data['route_names'].tolist()
        pos = data['body_poses'][-size - 9 :, :, ids, :3]
    if len(pos) < size + 9:
        raise ValueError('Insufficient standing history')
    pos = gaussian_filter1d(pos, 1.0, axis=0, mode='nearest')[-size - 1 : -1]
    scores = []
    for i, route in enumerate(routes):
        q, stride, _ = anatomy(pos[:, i])
        result = distances(signature(q, stride, 'rest'), recordings)
        scores.append(
            dict(
                route=route,
                **dict(zip(METRICS, result)),
                within_human_p90=bool((result <= limits).all())
            )
        )
    return dict(samples=size, human_windows=counts, p90=dict(zip(METRICS, limits)), scores=scores)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('take', type=Path)
    parser.add_argument('references', nargs='+', type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.take, args.references), indent=2))
