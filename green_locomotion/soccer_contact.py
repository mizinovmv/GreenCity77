"""Extract human kick windows from the motion of tracked soccer-ball markers."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from .human_motion import anatomy
from .train_human_motion import DT, HOLDOUT, TRAIN, VERIFICATION, markers, mirror


def launch_frame(points, valid, rate, foot_peak_s):
    """Locate the first observable launch motion, allowing for markers lost at impact."""
    velocities = np.diff(points, axis=0) * rate
    speeds = np.linalg.norm(velocities, axis=2)
    pairs = valid[1:] & valid[:-1]
    speeds = np.where(pairs, speeds, 0.0)
    lo = max(4, int((foot_peak_s - 0.20) * rate))
    hi = min(len(speeds) - 5, int((foot_peak_s + 0.20) * rate))
    for j in range(lo, hi):
        # Two markers establish motion, or one continues moving until it leaves view.
        active = speeds[j] > 0.45
        sustained = (speeds[j : j + 3] > 0.45).all(0).any()
        occlusion = not valid[j + 2 : j + 6].any()
        translation = np.median(velocities[j, pairs[j]], axis=0) if pairs[j].any() else np.zeros(3)
        direction = translation / max(np.linalg.norm(translation), 1e-8)
        coherent = (pairs[j] & ((velocities[j] @ direction) > 0.30)).sum() >= 2
        if not (active.sum() >= 2 or sustained or (occlusion and coherent)):
            continue
        was_static = (pairs[j - 4 : j] & (speeds[j - 4 : j] < 0.40)).sum(1)
        if (was_static >= 1).sum() < 2:
            continue
        if (speeds[j : j + 5] > 1.0).any():
            return j + 1, 'launch'
        if occlusion and coherent:
            return j + 1, 'movement_before_occlusion'
    raise ValueError('Ball motion is insufficient to align this kick')


def extract(path):
    import ezc3d

    c = ezc3d.c3d(str(path))
    labels = c['parameters']['POINT']['LABELS']['value']
    indices = [i for i, label in enumerate(labels) if label.lower().startswith('soccerball:')]
    if len(indices) < 2:
        raise ValueError(f'Expected at least two tracked ball markers in {path.name}')
    hz = float(c['parameters']['POINT']['RATE']['value'][0])
    ball = c['data']['points'][:3, indices].transpose(2, 1, 0) / 1000.0
    valid = c['data']['meta_points']['residuals'][0, indices].T >= 0
    valid &= np.isfinite(ball).all(2) & (np.linalg.norm(ball, axis=2) > 0.001)
    p = markers(path)
    q, stride, leg = anatomy(p)
    hip = p[:, 0].mean(1)
    feet = p[:, 2] - hip[:, None]
    ankle_speed = np.linalg.norm(np.gradient(feet, DT, axis=0), axis=2)
    peak, _ = np.unravel_index(ankle_speed.argmax(), ankle_speed.shape)
    frame, evidence = launch_frame(ball, valid, hz, peak * DT)
    contact_s = frame / hz
    event = round(contact_s / DT)
    # Estimate ball center from the last stationary observations and choose
    # the ankle closest to the ball at launch, independently of swing speed.
    visible = valid[frame - 4 : frame]
    center = np.median(ball[frame - 4 : frame][visible], axis=0)
    side = np.linalg.norm(p[event, 2] - center, axis=-1).argmin()
    if side == 1:
        q, stride = mirror(q, stride)
    window = slice(event - 30, event + 28)
    if event < 30 or len(q[window]) != 58:
        raise ValueError('Capture does not contain the full kick window')
    speed = np.linalg.norm(np.gradient(hip[:, :2], DT, axis=0), axis=1) / leg
    metadata = dict(
        contact_s=contact_s,
        ankle_peak_s=peak * DT,
        source=path.name,
        event_evidence=evidence,
        foot=('left', 'right')[side],
        sha256=sha256(path.read_bytes()).hexdigest(),
    )
    # Estimate the shot direction from consecutive visible ball-marker pairs.
    # Training captures retain enough measurements after launch to define this frame.
    change = np.diff(ball[frame : frame + 16], axis=0)
    good = valid[frame : frame + len(change)] & valid[frame + 1 : frame + len(change) + 1]
    good &= np.linalg.norm(change[:, :, :2], axis=2) * hz > 1.0
    if good.sum() >= 4:
        direction = np.median(change[good], axis=0)[:2]
        direction /= np.linalg.norm(direction)
        across = np.array([-direction[1], direction[0]])
        relative = (hip[window, :2] - center[:2]) @ np.column_stack((direction, across))
        relative /= leg[window, None]
        relative[:, 1] *= 1.0 if side == 1 else -1.0
        metadata['approach'] = relative.tolist()
    return q[window], stride[window], speed[window], metadata


def prepare(data, output):
    output.mkdir(parents=True, exist_ok=True)
    manifest = []
    for partition, group in [('train', TRAIN), ('heldout', HOLDOUT), ('verification', VERIFICATION)]:
        for take in group['kick'].split():
            q, stride, speed, meta = extract(data / (take + '.c3d'))
            np.savez_compressed(
                output / f'{partition}-kick-{take}.npz',
                q=q,
                stride=stride,
                speed=speed,
                contact_s=meta['contact_s'],
                source_sha256=meta['sha256'],
            )
            manifest.append(dict(split=partition, **meta))
    (output / 'ball-contact-events.json').write_text(json.dumps(manifest, indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('output', type=Path)
    a = parser.parse_args()
    prepare(a.data, a.output)
