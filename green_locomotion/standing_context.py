"""Fit a settled stance by releasing running control and tracking quiet arms."""

import argparse
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from scipy.ndimage import gaussian_filter1d
import torch
from torch import nn

from .human_motion import anatomy
from .train_human_motion import DT, markers


class StandingContext(nn.Module):
    def __init__(self, actor, release):
        super().__init__()
        self.actor = actor
        self.release = release

    def forward(self, x, command, feedback):
        # Upper and lower body use the same transient blend after stopping.
        blend = feedback[:, 52:53]
        gait = command[:, 1:2] * (1 - self.release * blend)
        return self.actor(x, torch.cat((command[:, :1], gait), dim=1), feedback)


def quiet_arms(path, frames):
    p = markers(path)
    q = anatomy(p)[0]
    ankle_speed = np.linalg.norm(np.gradient(p[:, 2], DT, axis=0), axis=2).max(1)
    windows = []
    for start in range(0, len(q) - frames + 1, 10):
        stop = start + frames
        if np.quantile(ankle_speed[start:stop], 0.9) < 0.15:
            speed = abs(np.diff(q[start:stop, :6], axis=0)).mean() / DT
            windows.append((speed, start))
    if not windows:
        raise ValueError(f'No supported quiet-arm interval in {path}')
    # Use the median supported interval to avoid choosing an unusually quiet frame.
    _, first = sorted(windows)[len(windows) // 2]
    excursion = q[first : first + frames, :6]
    excursion = excursion - excursion.mean(0)
    return np.concatenate((excursion, excursion[-2:0:-1])), first


def fit(args):
    with ZipFile(args.actor) as z:
        extras = {n.split('/extra/', 1)[1]: b'' for n in z.namelist() if '/extra/' in n}
    source = torch.jit.load(str(args.actor), map_location='cpu', _extra_files=extras)
    with np.load(BytesIO(extras['motions.npz'])) as d:
        lib = dict(d)
    fit_info = {'run_release': args.release}
    if args.arms:
        curve = lib['standing_sequence'].copy()
        excursion, start = quiet_arms(args.arms, len(curve) // 2 + 1)
        excursion *= args.arm_gain
        curve[:, :6] = curve[:, :6].mean(0) + excursion
        curve[:, 12:18] = gaussian_filter1d(excursion, 1.0, order=1, axis=0, mode='wrap') / DT
        lib['standing_sequence'] = curve
        fit_info.update(arm_reference=args.arms.stem, start_frame=start, arm_gain=args.arm_gain)
    lib['settled_running_feedback'] = True
    buf = BytesIO()
    np.savez(buf, **lib)
    extras['motions.npz'] = buf.getvalue()
    extras['standing-context.json'] = json.dumps(fit_info)
    result = torch.jit.script(StandingContext(source, args.release).eval())
    torch.jit.save(result, str(args.output), _extra_files=extras)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--actor', type=Path, required=True)
    ap.add_argument('--arms', type=Path)
    ap.add_argument('--arm-gain', type=float, default=1.0)
    ap.add_argument('--release', type=float, required=True)
    ap.add_argument('--output', type=Path, required=True)
    fit(ap.parse_args())
