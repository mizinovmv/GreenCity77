"""Export a deployment checkpoint with fixed motion and contact calibration."""

import argparse
from io import BytesIO
import json
from pathlib import Path
import numpy as np
import torch


def calibrate(args):
    extras = {
        name: b''
        for name in (
            'training.json',
            'motions.npz',
            'feedback.json',
            'population.json',
            'ppo.json',
            'standing.json',
            'strike.json',
            'run-fit.json',
            'kick-fit.json',
        )
    }
    actor = torch.jit.load(str(args.actor), map_location='cpu', _extra_files=extras)
    if args.contact_from:
        contact = torch.jit.load(str(args.contact_from), map_location='cpu')
        actor.calibration.copy_(contact.calibration * args.contact_scale)
    for task in ('run', 'kick'):
        source = getattr(args, task + '_tracking_from')
        if source:
            metadata = {'population.json': b''}
            optimized = torch.jit.load(str(source), map_location='cpu', _extra_files=metadata)
            getattr(actor, task + '_tracking').copy_(getattr(optimized, task + '_tracking'))
            extras[task + '-fit.json'] = metadata['population.json']
    if args.carriage_scale is not None:
        actor.carriage.mul_(args.carriage_scale)
    if args.walk_gain is not None:
        actor.walk_gain.fill_(args.walk_gain)
    if args.walk_smoothing is not None:
        actor.walk_smoothing.fill_(args.walk_smoothing)
    if args.walk_posture is not None:
        actor.walk_posture.copy_(torch.tensor(args.walk_posture))
    if args.kick is not None:
        actor.kick_adjust.copy_(torch.tensor(args.kick))
    if args.balance_from:
        from .train_motion_balance import BalanceMotor

        training = {'ppo.json': b''}
        previous = torch.jit.load(str(args.balance_from), map_location='cpu', _extra_files=training)
        actor.calibration.copy_(previous.base.calibration)
        combined = BalanceMotor(actor)
        combined.balance.load_state_dict(previous.balance.state_dict())
        combined.posture.copy_(previous.posture)
        combined.stance_feedback = hasattr(previous, 'balance_targets')
        actor = torch.jit.script(combined.eval())
        extras.update(training)
    with np.load(BytesIO(extras['motions.npz'])) as f:
        refs = dict(f)
    for key in (
        'intercept',
        'lane_gain',
        'steering_preview_s',
        'brake_preview_s',
        'signal_gain',
        'follow_time_s',
        'strike_recovery',
        'cruise_speed_m_s',
    ):
        value = getattr(args, key)
        if value is not None:
            refs[key] = float(value)
    buf = BytesIO()
    np.savez(buf, **refs)
    extras['motions.npz'] = buf.getvalue()
    extras['calibration.json'] = json.dumps(
        {k: str(v) if isinstance(v, Path) else v for k, v in vars(args).items()}
    )
    torch.jit.save(actor, str(args.output), _extra_files={k: v for k, v in extras.items() if v})


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('actor', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--balance-from', type=Path)
    p.add_argument('--contact-from', type=Path)
    p.add_argument('--run-tracking-from', type=Path)
    p.add_argument('--kick-tracking-from', type=Path)
    p.add_argument('--contact-scale', type=float, default=1.0)
    p.add_argument('--walk-posture', type=float, nargs=2, metavar=('ELBOW', 'SHOULDER'))
    p.add_argument('--kick', type=float, nargs=2, metavar=('LEG', 'ARM'))
    for name in (
        'carriage-scale',
        'walk-gain',
        'walk-smoothing',
        'intercept',
        'lane-gain',
        'steering-preview-s',
        'brake-preview-s',
        'signal-gain',
        'follow-time-s',
        'strike-recovery',
        'cruise-speed-m-s',
    ):
        p.add_argument('--' + name, type=float)
    calibrate(p.parse_args())
