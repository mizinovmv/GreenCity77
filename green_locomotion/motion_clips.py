"""Retargeted human reference trajectories for the shared motor actor."""

from pathlib import Path

import numpy as np

from .human_motion import MODES


def sample_clip(clips, stride, rate, mode, clock):
    """Interpolate measured human poses at the current gait or gesture phase."""
    n = clips.shape[1]
    gait = mode < 2
    frequency = np.where(mode == 1, 9.0, 6.0)
    phase = np.arctan2(-rate[:, 0] / frequency, stride[:, 0]) / (2 * np.pi)
    u = np.where(gait, (phase % 1.0) * n, np.clip(clock, 0.0, 1.0) * (n - 1))
    lo = np.floor(u).astype(int) % n
    hi = np.where(gait, (lo + 1) % n, np.minimum(lo + 1, n - 1))
    mix = (u - np.floor(u))[:, None]
    return (1.0 - mix) * clips[mode, lo] + mix * clips[mode, hi]


def build_clips(directory: Path, bins=64, standing=None):
    """Each capture contributes one trajectory, independent of recording length."""
    from scipy.ndimage import gaussian_filter1d
    from .train_human_motion import DT, TRAIN

    result, neutral = [], []
    for mode in MODES[:-1]:
        curves = []
        for name in TRAIN[mode].split():
            with np.load(directory / f'train-{mode}-{name}.npz') as item:
                q, feet = item['q'], item['stride']
            dq = gaussian_filter1d(np.unwrap(q, axis=0), 1.0, order=1, axis=0) / DT
            if mode in ('walk', 'run'):
                dx = np.gradient(feet[:, 0], DT)
                angle = np.arctan2(-dx / (9.0 if mode == 'run' else 6.0), feet[:, 0])
                centers = np.arange(bins) * 2 * np.pi / bins
                weight = np.exp(15.0 * (np.cos(centers[:, None] - angle) - 1.0))
                weight /= weight.sum(axis=1, keepdims=True)
                curve = weight @ np.column_stack((q, dq))
                # Mirror a half-cycle to enforce the same left and right mechanics.
                other = np.roll(curve, bins // 2, axis=0).copy().reshape(bins, 2, 12)
                other[:, :, :10] = (
                    other[:, :, :10].reshape(bins, 2, 5, 2)[:, :, :, ::-1].reshape(bins, 2, 10)
                )
                other[:, :, 11] *= -1.0
                curve = 0.5 * (curve + other.reshape(bins, 24))
            else:
                curve = np.column_stack(
                    [
                        np.interp(np.linspace(0, 1, bins), np.linspace(0, 1, len(q)), col)
                        for col in np.column_stack((q, dq)).T
                    ]
                )
                if mode in ('speak', 'signal'):
                    neutral.append(
                        q[
                            np.argsort(
                                np.linalg.norm(dq, axis=1) + 2.0 * np.max(np.abs(q[:, :2]), axis=1)
                            )[: max(2, len(q) // 8)]
                        ]
                    )
            curves.append(curve)
        result.append(np.median(curves, axis=0))
    rest = np.r_[np.median(np.concatenate(neutral), axis=0), np.zeros(12)]
    idle = np.tile(rest, (bins, 1))
    if standing is not None:
        from .train_human_motion import markers, sequence

        q, _, _ = sequence(markers(standing), 'rest')
        # A single relaxed posture biases the elbow angle across subjects.
        # Retain the measured variations around the training library's neutral pose.
        n = min(200, len(q))
        q = gaussian_filter1d(q[:n], 2.0, axis=0)
        if n < 200:
            q = np.column_stack(
                [np.interp(np.linspace(0, n - 1, 200), np.arange(n), col) for col in q.T]
            )
        q = q - np.mean(q, axis=0) + rest[:12]
        loop = np.concatenate((q, q[-2:0:-1]), axis=0)
        derivative = gaussian_filter1d(loop, 1.0, order=1, axis=0, mode='wrap') / DT
        frames = np.linspace(0, len(loop) - 1, bins).round().astype(int)
        idle = np.column_stack((loop, derivative))[frames]
    result.append(idle)
    return np.asarray(result, dtype=np.float32)


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('references', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--standing', type=Path, help='Optional CMU standing-still training recording')
    args = parser.parse_args()
    data = dict(version=1, clips=build_clips(args.references, standing=args.standing))
    if args.standing:
        data['rest_period_s'] = 7.96
    np.savez_compressed(args.output, **data)
