"""Load the street slice with Green, measure speed and check contacts, door and cart."""
import argparse
import json
import os
import platform
import time
from pathlib import Path

from .assets.pack import write_city_assets
from .street_slice import PROFILES, apply_city_scene, load_layout

WARMUP, MEASURE, CHECK = 150, 500, 200
DOOR_FORCE_N, CART_FORCE_N = 80., 60.


def evaluate_checks(row, curb_top):
    """Fail-closed verdict for one control run."""
    reasons = []
    if row['fallen']:
        reasons.append('robot_fell')
    if row['foot_contact_fraction'] < .95:
        reasons.append('no_pavement_contact')
    if row['probe_force_n'] <= 1. or abs(row['probe_bottom_z'] - curb_top) > .015:
        reasons.append('no_curb_contact')
    if row['door_angle_deg'] < 5.:
        reasons.append('door_did_not_move')
    if row['cart_moved_m'] < .05:
        reasons.append('cart_did_not_move')
    return reasons


def main():
    from isaaclab.app import add_launcher_args, launch_simulation
    parser = argparse.ArgumentParser()
    parser.add_argument('--profile', choices=PROFILES, required=True)
    parser.add_argument('--checks', action='store_true', help='Apply door and cart forces after the speed window')
    parser.add_argument('--station', choices=('kick', 'throw', 'bar_low', 'bar_high', 'delivery'))
    parser.add_argument('--quay-probes', action='store_true')
    parser.add_argument('--lane', '--curb', dest='lane',
                        choices=('flat', 'curb05', 'curb10', 'curb15', 'ramp', 'stairs', 'uneven'))
    parser.add_argument('--down', action='store_true')
    parser.add_argument('--courtyard', action='store_true')
    parser.add_argument('--terrain', choices=('city', 'light'))
    parser.add_argument('--visuals', action='store_true')
    parser.add_argument('--seed', type=int, default=17)
    parser.add_argument('--asset-root', type=Path, default=Path('city-assets'))
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    if args.station and (args.terrain or args.lane or args.quay_probes or args.checks or args.visuals):
        parser.error('--station loads an independent physical court')
    if args.station:
        args.courtyard = True
    if args.quay_probes and (args.terrain != 'light' or not args.courtyard or args.lane):
        parser.error('quay probes require --terrain light --courtyard')
    if args.lane and args.terrain != 'light' or args.down and not args.lane:
        parser.error('--lane requires --terrain light and --down requires --lane')
    if args.terrain == 'light' and (args.checks or args.visuals):
        parser.error('street checks and visuals require the city scene')
    from green_diagnostic.run import diagnostic_kit_args
    args.kit_args = diagnostic_kit_args(1, args.kit_args)
    layout = load_layout()
    sim_name = layout['profiles'][args.profile]['sim_profile']
    import green_locomotion.wbc_task as wbc_task
    from green_locomotion.actuator_profile import enable_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile
    enable_profile(wbc_task, 'real-v1', load_sim_profile(sim_name)['dt'])
    from green_locomotion.wbc_policy import NativeGreenWBC
    import torch
    cfg = wbc_task.GreenWBCCfg()
    cfg.scene.num_envs, cfg.seed = (2 if args.quay_probes else 1), args.seed
    if args.quay_probes:
        cfg.scene.env_spacing = 80.
    apply_sim_profile(cfg, sim_name)
    measure_window = 2 * MEASURE if args.lane else MEASURE
    cfg.episode_length_s = (WARMUP + measure_window + CHECK) * .02 + 2
    report = {'profile': args.profile, 'sim_profile': sim_name, 'seed': args.seed, 'layout': layout['name'], 'execution_error': None,
              'source': 'Isaac simulation, not hardware', 'parameters': layout['parameters'], 'windows': dict(warmup=WARMUP, measure=measure_window),
              'command': ' '.join(os.sys.argv), 'host': platform.node()}
    with launch_simulation(cfg, args):
        asset_root = args.asset_root.resolve()
        if args.station:
            cfg.scene.ground = None
        elif args.terrain != 'light':
            write_city_assets(asset_root, layout)
            if args.visuals:
                from .assets.coast import write_surroundings
                write_surroundings(asset_root, layout)
            apply_city_scene(cfg, layout, args.profile, asset_root, visuals=args.visuals)
        if args.terrain:
            from .terrain import apply_terrain, load_terrain
            terrain = load_terrain()
            origin = terrain['city_origin_xy'] if args.terrain == 'city' else (
                -terrain['start_x'], -terrain['lane_width'] / 2)
            if args.terrain == 'light':
                cfg.scene.ground = None
            height_offset = 0.
            if args.lane:
                lane = list(terrain['lanes']).index(args.lane)
                start = terrain['goal_x'] if args.down else terrain['start_x']
                height_offset = terrain['lanes'][args.lane][-1][2] if args.down else 0.
                origin = (-start, -lane * terrain['lane_pitch'] - terrain['lane_width']/2)
            apply_terrain(cfg, terrain, origin, reverse=args.down, height_offset=height_offset)
            report['terrain'] = args.terrain
        if args.courtyard:
            from .courtyard import apply_courtyard
            courtyard = apply_courtyard(cfg, probe_contacts=args.quay_probes, station=args.station)
            if args.quay_probes:
                ox, oy = courtyard['origin_xy']
                cfg.scene.quay_football.init_state.pos = (ox+4.8, oy+2., .4)
                cfg.scene.quay_football.init_state.lin_vel = (3., 0., 0.)
                cfg.scene.quay_basketball.init_state.pos = (ox+5., oy+6., 1.65)
        env = wbc_task.make_env(cfg)
        try:
            from pxr import Usd, UsdPhysics
            import omni.usd
            prims = list(Usd.PrimRange.Stage(omni.usd.get_context().get_stage(), Usd.TraverseInstanceProxies()))
            report['physics_counts'] = {api.__name__: sum(p.HasAPI(api) for p in prims)
                                        for api in (UsdPhysics.RigidBodyAPI, UsdPhysics.CollisionAPI)}
            report['visuals'] = args.visuals
            ids = torch.arange(cfg.scene.num_envs, device=env.device)
            env.reset(env_ids=ids, seed=args.seed)
            policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
            sensor = env.scene.sensors['contact_forces']
            feet = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)[0]
            if args.courtyard:
                from .quay_scoring import QuayEpisode
                scores = [QuayEpisode(courtyard) for _ in ids]
                origin = torch.tensor([*courtyard['origin_xy'], 0.], device=env.device)
            contacts, row = [], None

            robot = env.scene['robot']
            ankle_ids = robot.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)[0]
            drive = robot.actuators['green_wbc']
            saturated_steps = 0
            stable_goal_steps = 0

            def advance(count, record=False):
                nonlocal row, saturated_steps, stable_goal_steps
                for _ in range(count):
                    policy.command({'lin_vel_x': .45 if args.lane and record else 0., 'ang_vel_z': 0.})
                    env.step(policy.action(env))
                    if args.courtyard:
                        for idx in range(len(scores)):
                            positions = {name: (env.scene['quay_'+name].data.root_pos_w.torch[idx] - origin - env.scene.env_origins[idx]).tolist()
                                         for name in ('football', 'basketball', 'parcel')}
                            forces = [float(env.scene.sensors['touch_'+name].data.normal_force_matrix_w.torch[idx].norm(dim=-1).max())
                                      for name in ('bar_0', 'bar_1', 'parcel')]
                            speed = float(env.scene['quay_parcel'].data.root_lin_vel_w.torch[idx].norm())
                            scores[idx].update(positions, forces, speed, env.step_dt)
                    row = env.green_forward_runs[0].report()
                    if args.lane and record:
                        limits = robot.data.joint_effort_limits.torch[0, drive.joint_indices]
                        saturated_steps += int((drive.applied_effort[0].abs() >= .99 * limits).any())
                        feet_x = robot.data.body_pos_w.torch[0, ankle_ids, 0]
                        stable_goal_steps = stable_goal_steps + 1 if bool((feet_x >= abs(terrain['goal_x'] - terrain['start_x'])).all()) else 0
                        if row['fallen'] or stable_goal_steps >= 10:
                            break
                    if record:
                        force = sensor.data.net_normal_forces_w_history.torch[0, :, feet].norm(dim=-1).amax(0)
                        contacts.append(bool((force > 5.).any()))

            with torch.inference_mode():
                if args.quay_probes:
                    advance(85)
                    first = [score.report() for score in scores]
                    other = {name: env.scene['quay_'+name].data.root_pos_w.torch[1].clone()
                             for name in ('basketball', 'football', 'parcel')}
                    env.reset(env_ids=ids[:1], seed=args.seed)
                    policy.reset([0])
                    scores[0] = QuayEpisode(courtyard)
                    if scores[0].goals or scores[0].baskets or scores[1].report() != first[1]:
                        raise ValueError('score reset affected the other court')
                    unchanged = all(torch.equal(value, env.scene['quay_'+name].data.root_pos_w.torch[1])
                                    for name, value in other.items())
                    advance(85)
                    replay = [score.report() for score in scores]
                    from .quay_scoring import at_receiver
                    parcel = env.scene['quay_parcel'].data
                    received = [at_receiver(courtyard['delivery'], score.previous['parcel'],
                                            float(parcel.root_lin_vel_w.torch[idx].norm()))
                                for idx, score in enumerate(scores)]
                    report['probes'] = dict(first=first, replay=replay, isolated=unchanged,
                                            received=received, bar_contact_source='gravity test mass')
                    if not all(received) or not all(row['held'] == [True, False] and row['delivery'] == 'pickup'
                                                    for row in first+replay):
                        raise ValueError('bar load or delivery receiver probe failed')
                    if not unchanged or not all(row['goals'] == row['baskets'] == 1 for row in first+replay):
                        raise ValueError('quay probe scoring or isolated replay failed')
                advance(WARMUP)
                started = time.perf_counter()
                advance(measure_window, record=True)
                wall = time.perf_counter() - started
                measured_steps = len(contacts) + int(bool(args.lane and (row['fallen'] or stable_goal_steps >= 10)))
                sim_seconds = measured_steps * env.step_dt
                if args.lane:
                    report['curb'] = dict(lane=args.lane, direction='down' if args.down else 'up',
                        verdict='fall' if row['fallen'] else 'pass' if stable_goal_steps >= 10 else 'timeout',
                        saturation_fraction=saturated_steps / measured_steps,
                        final_x_m=float(robot.data.root_pos_w.torch[0, 0]))
                report.update(physics_dt_s=cfg.sim.dt, physics_steps=measured_steps * cfg.decimation, wall_s=wall,
                              physics_steps_per_s=measured_steps * cfg.decimation / wall, realtime_factor=sim_seconds / wall,
                              foot_contact_fraction=sum(contacts) / max(1, len(contacts)), fallen=bool(row['fallen']))
                if args.courtyard:
                    report['courtyard'] = [score.report() for score in scores]
                if args.checks:
                    door, cart, probe = env.scene['city_door'], env.scene['city_cart'], env.scene['city_probe']
                    leaf = door.body_names.index('leaf')
                    chassis = cart.body_names.index('chassis')
                    start = cart.data.root_pos_w.torch[0, :2].clone()
                    wheel_start = cart.data.joint_pos.torch[0].clone()
                    door.permanent_wrench_composer.set_forces_and_torques_index(
                        forces=torch.tensor([[[-DOOR_FORCE_N, 0., 0.]]], device=env.device), torques=torch.zeros((1, 1, 3), device=env.device),
                        body_ids=[leaf], env_ids=ids, is_global=True)
                    cart.permanent_wrench_composer.set_forces_and_torques_index(
                        forces=torch.tensor([[[CART_FORCE_N, 0., 0.]]], device=env.device), torques=torch.zeros((1, 1, 3), device=env.device),
                        body_ids=[chassis], env_ids=ids, is_global=True)
                    advance(CHECK)
                    force = env.scene.sensors['city_probe_contact'].data.net_normal_forces_w_history.torch[0].norm(dim=-1).amax()
                    bottom = float(probe.data.root_pos_w.torch[0, 2]) - layout['curb_probe']['size'][2] / 2
                    checks = dict(foot_contact_fraction=report['foot_contact_fraction'], fallen=bool(row['fallen']), probe_force_n=float(force),
                                  probe_bottom_z=bottom, door_angle_deg=float(torch.rad2deg(door.data.joint_pos.torch[0, 0]).abs()),
                                  cart_moved_m=float((cart.data.root_pos_w.torch[0, :2] - start).norm()))
                    report['door_debug'] = dict(joints=list(door.joint_names), bodies=list(door.body_names),
                        root=door.data.root_pos_w.torch[0].tolist(), leaf=door.data.body_pos_w.torch[0, leaf].tolist(),
                        angle_rad=door.data.joint_pos.torch[0].tolist(), velocity=door.data.joint_vel.torch[0].tolist(),
                        limits=door.data.joint_pos_limits.torch[0].tolist())
                    report['cart_wheel_rotation_rad'] = (cart.data.joint_pos.torch[0] - wheel_start).abs().tolist()
                    reasons = evaluate_checks(checks, layout['boxes']['curb'][5])
                    report.update(checks=checks, check_reasons=reasons, checks_passed=not reasons)
        except Exception as error:
            report['execution_error'] = repr(error)
        finally:
            Path('result.json').write_text(json.dumps(report, indent=1) + '\n')
            env.close()
    if report['execution_error'] or (args.checks and not report.get('checks_passed')):
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
