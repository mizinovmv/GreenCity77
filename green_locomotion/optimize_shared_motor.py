"""Fit the running feedback gains by population search in contact simulation."""

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path

import numpy as np


def optimize(args):
    from isaaclab.app import launch_simulation
    from green_locomotion import wbc_task
    from green_locomotion.old_wbc import load_controller_config
    from green_locomotion.actuator_profile import enable_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile
    from green_city.run_green_city_77_ import reset_fleet, world_geometry, run_episode
    from green_city.green_city_77_neighborhood import assign_residents
    from green_locomotion.evaluate_human_motion import signature, compare
    from green_locomotion.human_motion import anatomy, joint_ids
    import torch

    rng = np.random.default_rng(args.seed)
    count = args.population
    soccer = args.tracking == 'kick'
    if soccer and (count != 8 or args.generations != 1):
        raise ValueError('Start a fresh eight-ball scene for each generation')
    mode = 'kick' if soccer else 'run'
    buffer_name = (args.tracking + '_tracking') if args.tracking else 'calibration'
    residents = assign_residents(args.seed)
    courier = next(a for a in residents if (a.route.duty == "football" if soccer else a.running))
    assignments = []
    for i in range(count):
        origin = (-59.0 + 29.0 * (i // 8), -10.0 + 2.85 * (i % 8))
        if soccer:
            origin = (courier.route.start[0], -10.0 + 2.85 * i)
        route = replace(courier.route, name=f'runner_{i}', start=origin)
        assignments.append(replace(courier, route=route))
    cfg = wbc_task.GreenWBCCfg()
    apply_sim_profile(cfg, 'balanced')
    enable_profile(wbc_task, 'real-v1', load_sim_profile('balanced')['dt'])
    cfg.scene.num_envs = count
    cfg.scene.filter_collisions = False
    cfg.scene.sky_light = None
    cfg.terminations.fall = None
    cfg.episode_length_s = 23.0
    cfg.seed = args.seed
    cfg.events.reset.func = reset_fleet
    cfg.events.reset.params = {'starts': [(*a.start_xy, a.route.heading) for a in assignments]}
    conf = load_controller_config(os.environ['GREEN_WBC_FREEZE'])
    lower = np.array([0.05, 0.0, -2.0, -2.0, -0.65, -0.65, -0.16, -0.1, -0.23, 0.0])
    upper = np.array([1.3, 1.0, 2.0, 2.0, 0.65, 0.65, 0.55, 0.55, 0.35, 1.15])
    mean = np.array([0.60, 0.20, 0.0, 0.0, 0.0, 0.0, 0.12, 0.12, 0.08, 0.78])
    spread = np.array([0.38, 0.30, 0.85, 0.85, 0.28, 0.28, 0.16, 0.18, 0.15, 0.28])
    if args.foot_placement:
        lower = np.array([-2.0, -2.0, -2.0, -2.0, -0.30, -0.30, -0.35, -0.65, -0.60, -0.60])
        upper = -lower
        mean = np.array([0.20, 0.70, 0.20, 0.8, 0.05, 0.07, 0.07, 0.0, 0.05, 0.0])
        spread = upper * 0.48
    if args.carriage:
        lower = np.array([0.0, 0.0, -0.24, 0.0, 0.0, -2.0])
        upper = np.array([0.67, 0.32, 0.38, 1.05, 0.33, 2.0])
        mean = np.array([0.27, 0.12, 0.06, 0.35, 0.09, 0.10])
        spread = (upper - lower) * 0.32
        buffer_name = 'carriage'
    if args.tracking:
        lower = np.zeros(7)
        upper = np.array([0.80, 1.4, 0.9, 1.3, 0.85, 0.85, 0.85])
        mean = np.array([0.15, 0.60, 0.30, 0.58, 0.25, 0.35, 0.21])
        spread = upper * 0.36
    if args.warm_start:
        initial = torch.jit.load(str(args.actor), map_location='cpu')
        mean = getattr(initial, buffer_name).numpy().copy()
        spread *= 0.45
    distinct = count // args.replicates
    refs = []
    for path in args.references.glob(f'train-{mode}-*.npz'):
        d = np.load(path)
        refs.append(signature(d['q'], d['stride'], mode))
    best_score = float('inf')
    best = None
    all_trials = []
    with launch_simulation(cfg, args):
        world_geometry(cfg, args.district, None)
        if soccer:
            from green_city.green_city_77_sport import spawn_balls

            spawn_balls(cfg, assignments)
        env = wbc_task.make_env(cfg, shared_world=True, controller_config=conf)
        robot = env.scene['robot']
        reset_methods = {n: getattr(robot, n) for n in dir(robot) if n.startswith('write_root_')}
        try:
            for generation in range(args.generations):
                pop = np.clip(mean + rng.normal(size=(distinct, len(mean))) * spread, lower, upper)
                pop[0] = mean
                pop[1] = np.zeros_like(mean) if best is None else best
                pop = np.tile(pop, (args.replicates, 1))
                # Each episode resets before installing the root-write guard for every physics step.
                for name, method in reset_methods.items():
                    setattr(robot, name, method)
                report = run_episode(
                    env,
                    assignments,
                    14.0 if soccer else 21.0,
                    args.seed,
                    lane_feedback=True,
                    run_spring=True,
                    walk_rhythm=True,
                    shared_motor=args.actor,
                    controller_config=conf,
                    record_poses=True,
                    population_parameters=pop,
                )
                with np.load('physics-observations.npz') as d:
                    xyz = d['body_poses'][:, :, joint_ids(d['body_names'].tolist()), :3]
                scores = []
                for i, row in enumerate(report['missions']):
                    gait = row.get('running', {})
                    window = gait.get('window_s')
                    if soccer:
                        contact = row['ball']['first_contact_s']
                        window = (contact - 0.60, contact + 0.56) if contact is not None else None
                    err = [180.0, 360.0, 180.0]
                    if window:
                        lo, hi = np.round(np.array(window) / 0.02).astype(int)
                        q, s, _ = anatomy(xyz[lo:hi, i])
                        if soccer and row['ball'].get('striking_foot') == 'right':
                            from .train_human_motion import mirror

                            q, s = mirror(q, s)
                        if len(q) > 10:
                            err = np.mean(
                                [compare(signature(q, s, mode), ref) for ref in refs], axis=0
                            ).tolist()
                    score = err[0] + 0.045 * err[1] + 0.035 * err[2] + (0 if row['success'] else 55.0)
                    if not soccer and not gait.get('running_verified'):
                        score += 10.0
                    if not row.get('reached_at_s'):
                        score += 20.0
                    # Prefer a sustained alternating flight gait among successful episodes.
                    if not soccer:
                        score += 3.0 * (1.0 - (gait.get('alternation_fraction') or 0.0))
                    if not soccer and gait.get('running_style') != 'aerial_run':
                        score += 2.0
                    scores.append(score)
                    all_trials.append(
                        dict(
                            generation=generation,
                            robot=i,
                            parameters=pop[i].tolist(),
                            reason=row['reason'],
                            errors=err,
                            score=score,
                        )
                    )
                scores = np.asarray(scores).reshape(args.replicates, distinct).max(axis=0)
                elite = np.argsort(scores)[: max(2, distinct // 4)]
                if scores[elite[0]] < best_score:
                    best_score = scores[elite[0]]
                    best = pop[elite[0]].copy()
                mean = pop[elite].mean(0)
                spread = np.maximum(
                    0.55 * spread + 0.45 * pop[elite].std(0),
                    (upper - lower) * 0.035,
                )
                Path('population-results.json').write_text(json.dumps(all_trials, indent=2))
                extras = {
                    k: b''
                    for k in (
                        'motions.npz',
                        'training.json',
                        'feedback.json',
                        'ppo.json',
                        'calibration.json',
                    )
                }
                model = torch.jit.load(str(args.actor), map_location='cpu', _extra_files=extras)
                parameter = getattr(model, buffer_name)
                parameter.copy_(torch.as_tensor(best, dtype=parameter.dtype))
                extras['population.json'] = json.dumps(
                    dict(seed=args.seed, score=best_score, parameters=best.tolist())
                )
                torch.jit.save(model, 'optimized.pt', _extra_files=extras)
                print(
                    'Generation',
                    generation + 1,
                    'successful',
                    report['successful'],
                    'of',
                    count,
                    'best',
                    best_score,
                    best,
                    flush=True,
                )
        finally:
            env.close()


if __name__ == '__main__':
    from isaaclab.app import add_launcher_args

    p = argparse.ArgumentParser(description=__doc__)
    for k in ('actor', 'references', 'district'):
        p.add_argument('--' + k, type=Path, required=True)
    p.add_argument('--population', type=int, default=16, choices=(8, 16))
    p.add_argument('--carriage', action='store_true')
    p.add_argument('--tracking', choices=('run', 'kick'))
    p.add_argument('--foot-placement', action='store_true')
    p.add_argument('--warm-start', action='store_true')
    p.add_argument('--replicates', type=int, choices=(1, 2), default=1)
    p.add_argument('--generations', type=int, default=3)
    p.add_argument('--seed', type=int, default=131)
    add_launcher_args(p)
    p.set_defaults(device='cpu')
    optimize(p.parse_args())
