"""Run randomized Green assignments with live physics in one coastal district."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from secrets import randbits
import time

from .darsena_routes import Duty, FLEET_RANGE, MIN_START_SPACING_M, assign
from .darsena_sport import observe_balls, spawn_balls


def attach_fleet_actor(policy, env, checkpoint):
    """Use the trained actor with its flat-ground scan and native WBC joint mapping."""
    import torch

    weights = checkpoint.read_bytes()
    actor = torch.jit.load(BytesIO(weights), map_location=env.device).eval()
    robot = env.scene['robot']
    pelvis = robot.body_names.index('pelvis_link')

    def infer(observations):
        proprioception = torch.as_tensor(observations, device=env.device)
        # The collision deck is at z=0, so all 153 scan points have the same height.
        height = (robot.data.body_link_pos_w.torch[:, pelvis, 2:3] - .9).clamp(-.5, .5)
        return actor(torch.cat((proprioception, height.expand(-1, 153)), dim=1)).clamp(-10., 10.).cpu().numpy()

    policy.controller.inference = infer
    return sha256(weights).hexdigest()


def reset_fleet(env, env_ids, starts):
    import torch
    from isaaclab.envs.mdp import reset_scene_to_default
    from isaaclab.utils.math import quat_from_euler_xyz

    reset_scene_to_default(env, env_ids, reset_joint_targets=True)
    robot = env.scene['robot']
    assigned = torch.as_tensor(starts, dtype=torch.float32, device=env.device)[env_ids]
    pose = robot.data.default_root_pose.torch[env_ids].clone()
    pose[:, :2] = assigned[:, :2]
    zero = torch.zeros_like(assigned[:, 2])
    pose[:, 3:] = quat_from_euler_xyz(zero, zero, assigned[:, 2])
    robot.write_root_pose_to_sim_index(root_pose=pose, env_ids=env_ids)


def world_geometry(cfg, district, coast):
    import isaaclab.sim as sim
    from isaaclab.assets import AssetBaseCfg

    cfg.scene.ground = AssetBaseCfg(prim_path='/World/Darsena', collision_group=-1,
                                    spawn=sim.UsdFileCfg(usd_path=str(district)))
    if coast:
        cfg.scene.coast = AssetBaseCfg(prim_path='/World/Coast',
                                      spawn=sim.UsdFileCfg(usd_path=str(coast / 'surroundings.usda')))


def run_episode(env, assignments, seconds, seed, view=None, *, checkpoint=None, record_poses=False):
    import numpy as np
    import torch
    from isaaclab.utils.math import euler_xyz_from_quat
    from pxr import UsdPhysics
    from green_diagnostic.run import guard_root
    from green_locomotion.wbc_policy import NativeGreenWBC

    duties = [Duty(assignment) for assignment in assignments]
    robot = env.scene['robot']
    if robot.num_instances != len(duties) or env.scene.cfg.filter_collisions:
        raise RuntimeError('Expected all assigned robots in the same physical city')
    if not env.scene.stage.GetPrimAtPath('/World/Darsena/Collision/Deck').HasAPI(UsdPhysics.CollisionAPI):
        raise RuntimeError('The shared district deck has no collision')
    sensor = env.scene.sensors['contact_forces']
    feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
    env.reset(seed=seed)
    policy = NativeGreenWBC(env, os.environ['GREEN_WBC_FREEZE'])
    checkpoint_metadata = {}
    if checkpoint is not None:
        checkpoint_metadata = {'checkpoint': str(checkpoint),
                               'checkpoint_sha256': attach_fleet_actor(policy, env, checkpoint)}
    guard_root(robot)
    pose = robot.data.root_pose_w.torch.cpu().numpy().copy()
    starts = [a.start_xy for a in assignments]
    if not np.allclose(pose[:, :2], starts, atol=1e-4, rtol=0.):
        raise RuntimeError('Robot indices do not match their assigned spawn locations')
    first, second = np.triu_indices(len(starts), k=1)

    def minimum_spacing(xy):
        return float(np.linalg.norm(xy[first] - xy[second], axis=1).min())

    start_gap = minimum_spacing(pose[:, :2])
    if start_gap < MIN_START_SPACING_M:
        raise RuntimeError(f'Closest spawned robots are {start_gap:.3f} m apart')
    dt = env.step_dt
    steps = round(seconds / dt)
    recording = None
    if record_poses:
        from .darsena_recording import PoseRecorder

        recording = PoseRecorder(robot, assignments, steps, dt)
    now = time.monotonic()
    minimum_gap = start_gap
    with torch.inference_mode(), observe_balls(env, assignments) as balls:
        for step in range(steps):
            if view:
                view.before_step(step * dt)
            _, _, yaw = euler_xyz_from_quat(robot.data.root_quat_w.torch)
            yaw = yaw.cpu().numpy()
            vx, wz = np.array([duty.command(step*dt, p, y) for duty, p, y in zip(duties, pose, yaw)]).T
            policy.command({'lin_vel_x': vx, 'ang_vel_z': wz})
            _, _, terminated, truncated, _ = env.step(policy.action(env))
            if bool((terminated | truncated).any()):
                raise RuntimeError('Unexpected episode reset')
            pose = robot.data.root_pose_w.torch.cpu().numpy().copy()
            gravity = robot.data.projected_gravity_b.torch[:, 2].cpu().numpy()
            speeds = robot.data.root_lin_vel_w.torch[:, :2].norm(dim=-1).cpu().numpy()
            force = sensor.data.net_normal_forces_w_history.torch[:, :, feet].norm(dim=-1).amax(1).cpu().numpy()
            minimum_gap = min(minimum_gap, minimum_spacing(pose[:, :2]))
            for duty, p, g, f, v in zip(duties, pose, gravity, force, speeds):
                duty.observe((step+1)*dt, dt, p[:2], g, p[2], f, v)
            if recording is not None:
                recording.capture(step, robot, balls)
            if (step+1) % 250 == 0:
                print(f'{(step+1)*dt:.1f}s: {sum(d.complete for d in duties)}/{len(duties)} reached checkpoints', flush=True)
    elapsed = time.monotonic() - now
    if recording is not None:
        checkpoint_metadata['observations_sha256'] = recording.save(Path('physics-observations.npz'))
    rows = [dict(duty.report(), start_xy=start, final_xyz=p[:3].tolist(), depart_at_s=a.depart_at,
                 speed_command_m_s=a.speed, checkpoint_xy=[a.route.point(d) for d in a.route.checkpoints])
            for duty, a, start, p in zip(duties, assignments, starts, pose)]
    for row in rows:
        if row['route'] in balls:
            row['ball'] = balls[row['route']].report()
            if row['success'] and not row['ball']['success']:
                row.update(success=False, reason=row['ball']['reason'])
    return dict(seed=seed, robots=robot.num_instances, joints_per_robot=robot.num_joints,
                shared_world=True, physics_dt_s=env.cfg.sim.dt, control_dt_s=dt,
                physics_steps=steps*env.cfg.decimation, sim_seconds=steps*dt, wall_seconds=elapsed,
                minimum_start_spacing_m=round(start_gap, 3), minimum_robot_spacing_m=round(minimum_gap, 3),
                successful=sum(row['success'] for row in rows),
                missions=rows, **checkpoint_metadata)


def main():
    from isaaclab.app import add_launcher_args, launch_simulation

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int)
    parser.add_argument('--robots', type=int, choices=range(FLEET_RANGE[0], FLEET_RANGE[1]+1))
    parser.add_argument('--seconds', type=int, default=32)
    parser.add_argument('--profile', choices=('fast', 'balanced', 'reference'), default='balanced')
    parser.add_argument('--coast', type=Path, help='Built Sirocco city pack')
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--record-poses', action='store_true',
                        help='Save native body and ball observations for an offline cinematic')
    parser.add_argument('--checkpoint', type=Path, help='Frozen unified Green TorchScript actor')
    add_launcher_args(parser)
    parser.set_defaults(device='cpu')
    args = parser.parse_args()
    if not 1 <= args.seconds <= 120:
        parser.error('--seconds must be between 1 and 120')
    if args.seed is not None and not 0 <= args.seed < 2**32:
        parser.error('--seed must be an unsigned 32-bit integer')
    checkpoint = args.checkpoint.resolve() if args.checkpoint else None
    if checkpoint is not None and not checkpoint.is_file():
        parser.error('--checkpoint must be a file')
    coast = args.coast.resolve() if args.coast else None
    if coast and not (coast / 'surroundings.usda').is_file():
        parser.error('--coast must contain surroundings.usda')
    if args.record or args.record_poses:
        if not coast or any(not (coast / f'{preset}.jpg').is_file() for preset in ('sunset', 'twilight')):
            parser.error('Recording requires --coast with sunset.jpg and twilight.jpg')
    if args.record_poses and checkpoint is None:
        parser.error('--record-poses requires --checkpoint for the frozen actor')

    from green_locomotion import wbc_task
    from green_locomotion.actuator_profile import enable_profile
    from green_locomotion.sim_profile import apply_sim_profile, load_sim_profile

    seed = randbits(32) if args.seed is None else args.seed
    assignments = assign(seed, args.robots)
    print(f'Darsena: seed {seed}, {len(assignments)} Green', flush=True)
    cfg = wbc_task.GreenWBCCfg()
    apply_sim_profile(cfg, args.profile)
    enable_profile(wbc_task, 'real-v1', load_sim_profile(args.profile)['dt'])
    cfg.scene.num_envs = len(assignments)
    cfg.scene.filter_collisions = False
    cfg.scene.sky_light = None
    cfg.terminations.fall = None
    cfg.episode_length_s, cfg.seed = args.seconds + 2, seed
    cfg.events.reset.func = reset_fleet
    cfg.events.reset.params = {'starts': [(*a.start_xy, a.route.heading) for a in assignments]}
    if args.record:
        from .darsena_camera import configure_video
        configure_video(cfg, args)
    with launch_simulation(cfg, args):
        from .assets.darsena import write_district
        district = write_district(Path('darsena.usda').resolve(), coast)
        world_geometry(cfg, district, coast)
        spawn_balls(cfg, assignments)
        env = wbc_task.make_env(cfg, shared_world=True)
        try:
            view = None
            if args.record or (coast and env.sim.has_gui):
                from .darsena_camera import DarsenaCamera
                view = DarsenaCamera(env, coast, args.seconds)
            result = run_episode(env, assignments, args.seconds, seed, view, checkpoint=checkpoint,
                                 record_poses=args.record_poses)
            result.update(profile=args.profile, coast=str(coast) if coast else None, recorded=args.record,
                          actuator_profile='real-v1 (simulation assumptions)')
            Path('fleet-result.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
            print(f'Darsena: {result["successful"]}/{result["robots"]} successful', flush=True)
        finally:
            env.close()
        if args.record:
            from .darsena_camera import VIDEO_NAME
            video = Path(VIDEO_NAME)
            if not video.is_file() or not video.stat().st_size:
                raise RuntimeError('Kit did not write the requested video')
        if result['successful'] != result['robots']:
            raise SystemExit(1)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
