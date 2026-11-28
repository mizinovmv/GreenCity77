"""Retargeted human reference trajectories for the shared motor actor."""

import numpy as np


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
