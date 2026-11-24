"""Identify a local kick controller from observed perturbations in contact simulation."""

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path

import numpy as np
import torch
from torch import nn
from scipy.ndimage import gaussian_filter1d

from .human_motion import anatomy, joint_ids
from .train_human_motion import TRAIN, mirror


EXTRA = (
    'motions.npz',
    'training.json',
    'feedback.json',
    'ppo.json',
    'population.json',
    'calibration.json',
    'strike.json',
    'identification.json',
    'soccer-references.json',
)


class IdentifiedStrike(nn.Module):
    def __init__(self, fitted):
        super().__init__()
        self.actor = fitted.actor
        self.register_buffer('curves', fitted.curves.detach().clone())
        self.register_buffer('coefficients', torch.zeros(8))
        # Use the recorded side of the kick to address each arm relative to the striking foot.
        masks = torch.zeros(2, 4, 25)
        for side in (0, 1):
            ipsi = 13 + side * 5
            contra = 13 + (1 - side) * 5
            masks[side, 0, ipsi : ipsi + 4] = 1
            masks[side, 1, contra : contra + 4] = 1
            masks[side, 2, 12] = 1
            masks[side, 3, :12] = 1
        self.register_buffer('masks', masks)

    def forward(self, x, command, feedback):
        base = self.actor(x, command, feedback[:, :50])
        side = feedback[:, 51].long()
        clock = feedback[:, 50].clamp(0, 1)
        index = clock * (self.curves.size(1) - 1)
        lo = index.long()
        mix = (index - lo)[:, None]
        curve = (1 - mix) * self.curves[side, lo] + mix * self.curves[
            side, (lo + 1).clamp_max(self.curves.size(1) - 1)
        ]
        weight = feedback[:, 52:] if feedback.size(1) == 60 else self.coefficients.expand(len(x), -1)
        after = ((clock - 0.39) / 0.28).clamp(0, 1)[:, None]
        after = after.square() * (3 - 2 * after)
        gain = (1 - after) * weight[:, :4] + after * weight[:, 4:]
        correction = curve * (gain[:, :, None] * self.masks[side]).sum(1)
        contact = (feedback[:, 48:50] / 0.065).clamp(0, 1)
        for j in (0, 3):
            correction[:, j:12:6] *= 1 - 0.72 * contact
        return base + feedback[:, 26:27] * correction


def export(actor, out, weights=None, history=None):
    extra = {k: b'' for k in EXTRA}
    source = torch.jit.load(str(actor), map_location='cpu', _extra_files=extra)
    if weights is None:
        source = torch.jit.script(IdentifiedStrike(source).eval())
    else:
        source.coefficients.copy_(torch.as_tensor(weights, dtype=source.coefficients.dtype))
        extra['identification.json'] = json.dumps(history)
    torch.jit.save(source, str(out), _extra_files={k: v for k, v in extra.items() if v})


def features(q):
    angles = np.unwrap(q, axis=0)
    smooth = gaussian_filter1d(angles, 1.0, axis=0, mode='nearest')
    # Preserve native speed and both the wind-up and the recovery after impact.
    return np.concatenate(
        (smooth[2::3].ravel(), (0.075 * np.gradient(smooth, 0.02, axis=0)[2::3]).ravel())
    )


def record(args):
    from isaaclab.app import launch_simulation
    from green_city.run_green_city_77_ import run_episode, reset_fleet, world_geometry
    from green_city.green_city_77_neighborhood import assign_residents
    from green_city.green_city_77_sport import spawn_balls
    from . import wbc_task
    from .actuator_profile import enable_profile
    from .sim_profile import apply_sim_profile, load_sim_profile
    from .old_wbc import load_controller_config

    cfg = wbc_task.GreenWBCCfg()
    apply_sim_profile(cfg, 'balanced')
    enable_profile(wbc_task, 'real-v1', load_sim_profile('balanced')['dt'])
    cfg.scene.num_envs = 8
    cfg.scene.filter_collisions = False
    cfg.scene.sky_light = None
    cfg.terminations.fall = None
    cfg.episode_length_s = 16.0
    cfg.seed = args.seed
    conf = load_controller_config(os.environ['GREEN_WBC_FREEZE'])
    footballer = next(a for a in assign_residents(args.seed) if a.route.duty == 'football')
    actors = []
    for i in range(8):
        route = replace(
            footballer.route, name=f'football_{i}', start=(footballer.route.start[0], -10 + 2.85 * i)
        )
        actors.append(replace(footballer, route=route, start_offset=args.start_offset))
    cfg.events.reset.func = reset_fleet
    cfg.events.reset.params = {'starts': [(*a.start_xy, a.route.heading) for a in actors]}
    rng = np.random.default_rng(args.seed)
    center = torch.jit.load(str(args.actor)).coefficients.numpy()
    # Orthogonal perturbations avoid wasting nearby trials on identical directions.
    signs = rng.choice([-1.0, 1.0], size=8)
    from scipy.linalg import hadamard

    weights = center + args.radius * hadamard(8) * signs
    weights[0] = center
    with launch_simulation(cfg, args):
        world_geometry(cfg, args.district, None)
        spawn_balls(cfg, actors)
        env = wbc_task.make_env(cfg, shared_world=True, controller_config=conf)
        try:
            report = run_episode(
                env,
                actors,
                14.0,
                args.seed,
                shared_motor=args.actor,
                controller_config=conf,
                lane_feedback=True,
                walk_rhythm=True,
                run_spring=True,
                record_poses=True,
                population_parameters=weights,
            )
            save_responses(report, weights, args.start_offset)
        finally:
            env.close()


def save_responses(report, weights, start_offset):
    with np.load('physics-observations.npz') as obs:
        names = obs['body_names'].tolist()
        poses = obs['body_poses'][:, :, joint_ids(names), :3]
        pelvis = obs['body_poses'][:, :, names.index('pelvis_link'), :3]
        start, dt = float(obs['first_sample_s']), float(obs['frame_period_s'])
    samples = []
    for i, row in enumerate(report['missions']):
        ball = row['ball']
        if ball['first_contact_s'] is None or ball['striking_foot'] not in ('left', 'right'):
            continue
        first = round((ball['first_contact_s'] - 0.60 - start) / dt)
        q, s, _ = anatomy(poses[first : first + 58, i])
        if ball['striking_foot'] == 'right':
            q, s = mirror(q, s)
        samples.append(
            dict(
                parameters=weights[i].tolist(),
                response=features(q).tolist(),
                success=row['success'],
                reason=row['reason'],
                ball=ball,
                route=row['route'],
                start_offset=start_offset,
                recovery=(
                    pelvis[first + 30 + np.array([25, 50, 75, 100, 125]), i, 1] - row['start_xy'][1]
                ).tolist(),
            )
        )
    Path('strike-responses.json').write_text(json.dumps(samples))
    print(
        'Observed contact on',
        len(samples),
        'of 8 trials;',
        report['successful'],
        'completed',
        flush=True,
    )


def fit(args):
    observations = [
        r for d in args.trials for r in json.loads((d / 'strike-responses.json').read_text())
    ]
    human = []
    for take in TRAIN['kick'].split():
        with np.load(args.references / f'train-kick-{take}.npz') as f:
            human.append(features(f['q']))
    reference = np.median(human, axis=0)
    if not observations:
        raise ValueError('The trials contain no measured ball contact')
    x = np.stack([r['parameters'] for r in observations])
    motion = np.stack([r['response'] for r in observations])
    recovery = np.stack([r['recovery'] for r in observations])
    y = np.column_stack((motion, 6.0 * recovery))
    reference = np.r_[reference, np.zeros(recovery.shape[1])]
    center = torch.jit.load(str(args.actor)).coefficients.numpy()
    # Estimate the local physical response independently within each starting geometry.
    labels = np.array([r['start_offset'] for r in observations])
    xc = x.copy()
    yc = y.copy()
    for g in np.unique(labels):
        mask = labels == g
        xc[mask] -= x[mask].mean(0)
        yc[mask] -= y[mask].mean(0)
    jac = np.linalg.solve(xc.T @ xc + np.eye(x.shape[1]) * 0.045, xc.T @ yc)
    prediction = (y - (x - center) @ jac).mean(0)
    err = reference - prediction
    delta = np.linalg.solve(jac @ jac.T + np.eye(len(center)) * 0.7, jac @ err)
    proposed = center + np.clip(delta, -args.trust, args.trust)
    if args.observed_best:
        # Select from physical successes according to the training-only motion objective.
        successful = np.array([i for i, r in enumerate(observations) if r['success']], dtype=int)
        if not len(successful):
            raise ValueError('No successful kick in these trials')
        loss = np.abs(motion[successful] - reference[: motion.shape[1]]).mean(axis=1)
        proposed = x[successful[np.argmin(loss)]]

    info = dict(
        selection='observed' if args.observed_best else 'local_regression',
        training_takes=TRAIN['kick'].split(),
        physical_trials=8 * len(args.trials),
        contact_windows=len(x),
        successful=sum(r['success'] for r in observations),
        geometries=sorted(set(labels.tolist())),
        coefficients=proposed.tolist(),
        trust=args.trust,
        jacobian_rank=int(np.linalg.matrix_rank(xc)),
        initial_error=float(np.mean(abs(err))),
        predicted_error=float(np.mean(abs(err - (proposed - center) @ jac))),
    )
    export(args.actor, args.output, proposed, info)
    print(json.dumps(info), flush=True)


if __name__ == '__main__':
    import sys

    cmd = sys.argv[1]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--actor', required=True, type=Path)
    if cmd in ('initialize', 'fit'):
        p.add_argument('--output', required=True, type=Path)
    if cmd == 'fit':
        p.add_argument('--trials', required=True, nargs='+', type=Path)
        p.add_argument('--references', required=True, type=Path)
        p.add_argument('--observed-best', action='store_true')
        p.add_argument('--trust', type=float, default=0.7)
    elif cmd == 'record':
        from isaaclab.app import add_launcher_args

        p.add_argument('--district', type=Path, required=True)
        p.add_argument('--seed', type=int, required=True)
        p.add_argument('--start-offset', type=float, default=0.0)
        p.add_argument('--radius', type=float, default=0.35)
        add_launcher_args(p)
    elif cmd != 'initialize':
        p.error('Expected initialize, record or fit')
    a = p.parse_args(sys.argv[2:])
    if cmd == 'initialize':
        export(a.actor, a.output)
    elif cmd == 'fit':
        fit(a)
    else:
        record(a)
