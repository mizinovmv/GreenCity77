"""Terrain-aware residual: height scan, stair curriculum and larger leg authority."""
import numpy as np

SCAN_RESOLUTION_M, SCAN_SIZE_M = .1, (1.6, .8)
SCAN_POINTS = 17 * 9
LEG_SCALE_RAD, BODY_SCALE_RAD = .3, .06
STEP_HEIGHTS_M = (.02, .16)
HIGH_STEP_HEIGHTS_M = (.08, .18)
TORQUE_MARGIN = .8
FALL_HEIGHT_M = .55
GATE_RELIEF_M = .02
LEVEL_UP_DISTANCE_M, LEVEL_DOWN_DISTANCE_M = 3., 1.2


def sample_terrain_commands(rng, count):
    """Mostly walk outward over the steps, with some arcs and standing."""
    modes = rng.choice(3, count, p=(.7, .15, .15))
    commands = np.zeros((count, 3), np.float32)
    forward, arc = modes == 0, modes == 1
    commands[forward, 0] = rng.uniform(.3, .8, int(forward.sum()))
    commands[arc, 0] = rng.uniform(.3, .6, int(arc.sum()))
    commands[arc, 2] = rng.choice((-1., 1.), int(arc.sum())) * rng.uniform(.2, .5, int(arc.sum()))
    return commands


def level_changes(distance, fallen):
    """Promote robots that left the platform, demote those that fell near it."""
    up = distance >= LEVEL_UP_DISTANCE_M
    down = fallen & (distance < LEVEL_DOWN_DISTANCE_M)
    return up, down


def joint_scales(names):
    return np.array([LEG_SCALE_RAD if any(part in name for part in ('hip', 'knee', 'ankle')) else BODY_SCALE_RAD
                     for name in names], np.float32)


def scaled_residual(policy, targets, residual, scales):
    import torch
    limits = torch.as_tensor(policy.limits, device=targets.device, dtype=targets.dtype)
    result = targets.clone()
    result[:, policy.action_ids] += scales * residual.clamp(-1., 1.)
    return torch.minimum(torch.maximum(result, limits[..., 0]), limits[..., 1])


def normalized_scan(sensor):
    """Terrain height below the base, in metres relative to nominal standing height."""
    data = sensor.data
    heights = data.pos_w.torch[:, 2:3] - data.ray_hits_w.torch[..., 2] - .9
    return heights.nan_to_num(0.).clamp(-.5, .5)


def stumble(sensor, feet):
    """Count feet pushed mostly sideways, which means hitting a step edge."""
    force = sensor.data.net_forces_w.torch[:, feet]
    return (force[..., :2].norm(dim=-1) > 2. * force[..., 2].abs().clamp(min=20.)).float().sum(1)


def scan_grid(device):
    """Body-frame scan points in the same order as the trained RayCaster grid."""
    import torch
    x = torch.arange(-SCAN_SIZE_M[0] / 2, SCAN_SIZE_M[0] / 2 + 1e-9, SCAN_RESOLUTION_M, device=device)
    y = torch.arange(-SCAN_SIZE_M[1] / 2, SCAN_SIZE_M[1] / 2 + 1e-9, SCAN_RESOLUTION_M, device=device)
    grid_x, grid_y = torch.meshgrid(x, y, indexing='xy')
    return grid_x.flatten(), grid_y.flatten()


def known_ground_scan(position, yaw, ground, grid):
    """Height scan of a known ground function, for one robot in evaluation."""
    import torch
    x, y = grid
    cos, sin = torch.cos(yaw), torch.sin(yaw)
    heights = position[2] - ground(position[0] + cos * x - sin * y, position[1] + sin * x + cos * y) - .9
    return heights.clamp(-.5, .5).unsqueeze(0)


class TerrainGate:
    """Enable the residual only near a height change, so flat-ground behavior stays the frozen WBC."""

    def __init__(self, relief_m=GATE_RELIEF_M, hold_controls=50, rise=.1, fall=.05):
        self.relief_m, self.hold_controls, self.rise, self.fall = relief_m, hold_controls, rise, fall
        self.timer, self.weight = 0, 0.

    def update(self, relief):
        if relief >= self.relief_m:
            self.timer = self.hold_controls
        if self.timer > 0:
            self.timer -= 1
            self.weight = min(1., self.weight + self.rise)
        else:
            self.weight = max(0., self.weight - self.fall)
        return self.weight


def attach_terrain_residual(env, policy, path, ground):
    """Wrap policy.action with an exported terrain residual for evaluation."""
    import torch
    from isaaclab.utils.math import euler_xyz_from_quat
    from .reference_gait import needs_stepping_reference
    from .residual import ResidualObserver, command_vector
    model = torch.jit.load(path, map_location=env.device).eval()
    observer = ResidualObserver(env.num_envs, env.device)
    robot, base_action = env.scene['robot'], policy.action
    pelvis = robot.body_names.index('pelvis_link')
    scales = torch.as_tensor(joint_scales(policy.native_names), device=env.device)
    grid = scan_grid(env.device)
    gate = TerrainGate()

    def action(active_env):
        targets = base_action(active_env)
        wbc = torch.as_tensor(policy.controller.last_obs, device=env.device).clone()
        yaw = euler_xyz_from_quat(robot.data.root_quat_w.torch)[2][0]
        scan = known_ground_scan(robot.data.body_pos_w.torch[0, pelvis], yaw, ground, grid)
        command = command_vector(policy, env.device)
        actor = torch.cat((observer.update(wbc, command), scan), dim=1)
        residual = model(actor).clamp(-1., 1.)
        if needs_stepping_reference(*command[0].tolist()):
            residual = torch.zeros_like(residual)
        residual = residual * gate.update(float(scan.max() - scan.min()))
        observer.previous = residual.detach().clone()
        return scaled_residual(policy, targets, residual, scales)

    policy.action = action


def height_above_ground(root_z, hit_z, origin_z):
    """Body height over the surface below it. Missing rays fall back to the spawn surface."""
    import torch
    ground = torch.where(torch.isfinite(hit_z), hit_z, origin_z)
    return root_z - ground


def terrain_fall(env):
    """Fall check relative to the local surface, because stair pits lie below world zero."""
    import torch
    robot = env.scene['robot']
    position = robot.data.root_pos_w.torch
    hits = env.scene.sensors['height_scanner'].data.ray_hits_w.torch[..., 2]
    height = height_above_ground(position[:, 2], hits[:, SCAN_POINTS // 2], env.scene.env_origins[:, 2])
    settled = env.episode_length_buf > 1
    fallen = ((height < FALL_HEIGHT_M) & settled) | (robot.data.projected_gravity_b.torch[:, 2] > -.6)
    sensor = env.scene.sensors['contact_forces']
    feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
    force = sensor.data.net_normal_forces_w_history.torch[:, :, feet].norm(dim=-1).amax(dim=1)
    env.green_sample = (position.clone(), force > 5., fallen.clone())
    return fallen


def torque_margin_penalty(torque_ratio):
    """Penalize only the part of each joint torque above the safe share of its limit."""
    excess = (torque_ratio.abs() - TORQUE_MARGIN).clamp(min=0.)
    return -2. * (excess ** 2).sum(-1)


def reset_on_terrain(env, env_ids):
    """Update the curriculum from the finished episode, then respawn with a random heading."""
    import torch
    from isaaclab.utils.math import quat_from_euler_xyz
    from .standing_task import mdp
    robot, terrain = env.scene['robot'], env.scene.terrain
    if isinstance(env_ids, slice):
        env_ids = torch.arange(env.num_envs, device=env.device)
    if hasattr(env, 'green_terrain_ready'):
        offset = robot.data.root_pos_w.torch[env_ids, :2] - env.scene.env_origins[env_ids, :2]
        fallen = env.termination_manager.terminated[env_ids]
        terrain.update_env_origins(env_ids, *level_changes(offset.norm(dim=1), fallen))
    mdp.reset_scene_to_default(env, env_ids, reset_joint_targets=True)
    pose = robot.data.default_root_pose.torch[env_ids].clone()
    pose[:, :3] += env.scene.env_origins[env_ids]
    count = len(env_ids)
    small = (torch.rand((count, 2), device=env.device) - .5) * .02
    yaw = (torch.rand(count, device=env.device) - .5) * 2. * torch.pi
    pose[:, 3:] = quat_from_euler_xyz(small[:, 0], small[:, 1], yaw)
    robot.write_root_pose_to_sim_index(root_pose=pose, env_ids=env_ids)


def apply_terrain_scene(cfg, heights=STEP_HEIGHTS_M):
    """Replace the flat ground with a curriculum of flat, up and down steps plus a height scanner."""
    from isaaclab.managers import EventTermCfg
    from isaaclab.sensors import RayCasterCfg, patterns
    from isaaclab.terrains import (MeshInvertedPyramidStairsTerrainCfg, MeshPlaneTerrainCfg, MeshPyramidStairsTerrainCfg,
                                   TerrainGeneratorCfg, TerrainImporterCfg)
    stairs = dict(step_height_range=tuple(heights), step_width=.8, platform_width=2.2, border_width=.4)
    generator = TerrainGeneratorCfg(size=(8., 8.), border_width=8., num_rows=8, num_cols=10, curriculum=True, seed=17,
        horizontal_scale=.1, vertical_scale=.005, slope_threshold=.75, use_cache=False, sub_terrains={
            'flat': MeshPlaneTerrainCfg(proportion=.2),
            'up': MeshInvertedPyramidStairsTerrainCfg(proportion=.4, **stairs),
            'down': MeshPyramidStairsTerrainCfg(proportion=.4, **stairs)})
    cfg.scene.ground = None
    cfg.scene.terrain = TerrainImporterCfg(prim_path='/World/ground', terrain_type='generator', terrain_generator=generator,
                                           max_init_terrain_level=1, collision_group=-1)
    cfg.scene.height_scanner = RayCasterCfg(prim_path='{ENV_REGEX_NS}/Robot/Geometry/root/pelvis_link',
        offset=RayCasterCfg.OffsetCfg(pos=(0., 0., 20.)), ray_alignment='yaw',
        pattern_cfg=patterns.GridPatternCfg(resolution=SCAN_RESOLUTION_M, size=list(SCAN_SIZE_M)),
        mesh_prim_paths=['/World/ground'], global_world_only=True, update_period=.02)
    cfg.events.reset = EventTermCfg(func=reset_on_terrain, mode='reset')
    cfg.terminations.fall.func = terrain_fall
