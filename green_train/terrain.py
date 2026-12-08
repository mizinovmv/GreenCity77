"""Curriculum terrain and height scan for the unified policy."""
SCAN_RESOLUTION_M, SCAN_SIZE_M = .1, (1.6, .8)
SCAN_POINTS = 17 * 9
STEP_HEIGHTS_M = (.02, .18)
TERRAIN_COLUMNS, FLAT_COLUMNS, TERRAIN_ROWS = 20, 14, 8
LEVEL_UP_DISTANCE_M, LEVEL_DOWN_DISTANCE_M = 3., 1.2
FALL_HEIGHT_M = .5


def level_changes(distance, fallen):
    return distance >= LEVEL_UP_DISTANCE_M, fallen & (distance < LEVEL_DOWN_DISTANCE_M)


def stair_height(level):
    """Lower bound of the stair height on a curriculum row; Isaac Lab adds up to one row of random difficulty."""
    low, high = STEP_HEIGHTS_M
    return low + (high - low) * level / TERRAIN_ROWS


def is_step_column(column):
    return column >= FLAT_COLUMNS


def normalized_scan(sensor):
    data = sensor.data
    heights = data.pos_w.torch[:, 2:3] - data.ray_hits_w.torch[..., 2] - .9
    return heights.nan_to_num(0., posinf=0., neginf=0.).clamp(-.5, .5)


def relief_ahead(heights):
    """Positive ground rise along the center row, 0.3 to 0.7 m ahead of the pelvis."""
    import torch
    center = SCAN_POINTS // 2
    surface = heights[:, center:center + 1]
    forward = heights[:, center + 3:center + 8]
    forward = torch.where(torch.isfinite(forward), forward, surface)
    rise = forward.amax(dim=1, keepdim=True) - surface
    return rise.nan_to_num(0., posinf=0., neginf=0.).clamp(0., STEP_HEIGHTS_M[1])


def height_above_ground(root_z, hit_z, origin_z):
    import torch
    return root_z - torch.where(torch.isfinite(hit_z), hit_z, origin_z)


def scan_grid(device):
    """Body-frame points in the same order as the RayCaster grid."""
    import torch
    x = torch.arange(-SCAN_SIZE_M[0] / 2, SCAN_SIZE_M[0] / 2 + 1e-9, SCAN_RESOLUTION_M, device=device)
    y = torch.arange(-SCAN_SIZE_M[1] / 2, SCAN_SIZE_M[1] / 2 + 1e-9, SCAN_RESOLUTION_M, device=device)
    grid_x, grid_y = torch.meshgrid(x, y, indexing='xy')
    return grid_x.flatten(), grid_y.flatten()


def known_ground_scan(position, yaw, ground, grid):
    """Height scan of a known ground function for one robot in evaluation."""
    import torch
    x, y = grid
    cos, sin = torch.cos(yaw), torch.sin(yaw)
    heights = position[2] - ground(position[0] + cos * x - sin * y, position[1] + sin * x + cos * y) - .9
    return heights.clamp(-.5, .5).unsqueeze(0)


def terrain_fall(env):
    """Fall check relative to the local surface, because stair pits lie below world zero."""
    import torch
    robot = env.scene['robot']
    position = robot.data.root_pos_w.torch
    hits = env.scene.sensors['height_scanner'].data.ray_hits_w.torch[..., 2]
    height = height_above_ground(position[:, 2], hits[:, SCAN_POINTS // 2], env.scene.env_origins[:, 2])
    settled = env.episode_length_buf > 1
    fallen = ((height < FALL_HEIGHT_M) & settled) | (robot.data.projected_gravity_b.torch[:, 2] > -.5)
    sensor = env.scene.sensors['contact_forces']
    feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
    force = sensor.data.net_normal_forces_w_history.torch[:, :, feet].norm(dim=-1).amax(dim=1)
    env.green_sample = (position.clone(), force > 5., fallen.clone())
    return fallen


def reset_on_terrain(env, env_ids):
    """Update the curriculum from the finished episode, then respawn with a random heading."""
    import torch
    from isaaclab.utils.math import quat_from_euler_xyz
    from green_locomotion.standing_task import mdp
    robot, terrain = env.scene['robot'], env.scene.terrain
    if isinstance(env_ids, slice):
        env_ids = torch.arange(env.num_envs, device=env.device)
    if hasattr(env, 'green_terrain_ready'):
        offset = robot.data.root_pos_w.torch[env_ids, :2] - env.scene.env_origins[env_ids, :2]
        terrain.update_env_origins(env_ids, *level_changes(offset.norm(dim=1), env.termination_manager.terminated[env_ids]))
    mdp.reset_scene_to_default(env, env_ids, reset_joint_targets=True)
    pose = robot.data.default_root_pose.torch[env_ids].clone()
    pose[:, :3] += env.scene.env_origins[env_ids]
    count = len(env_ids)
    small = (torch.rand((count, 2), device=env.device) - .5) * .02
    yaw = (torch.rand(count, device=env.device) - .5) * 2. * torch.pi
    pose[:, 3:] = quat_from_euler_xyz(small[:, 0], small[:, 1], yaw)
    robot.write_root_pose_to_sim_index(root_pose=pose, env_ids=env_ids)


def apply_terrain_scene(cfg, *, flat_only=False):
    """Flat columns for most skills and up and down stairs for the step skill."""
    from isaaclab.managers import EventTermCfg
    from isaaclab.sensors import RayCasterCfg, patterns
    from isaaclab.terrains import (MeshInvertedPyramidStairsTerrainCfg, MeshPlaneTerrainCfg, MeshPyramidStairsTerrainCfg,
                                   TerrainGeneratorCfg, TerrainImporterCfg)
    stairs = dict(step_height_range=STEP_HEIGHTS_M, step_width=.8, platform_width=2.2, border_width=.4)
    flat_share = 1. if flat_only else FLAT_COLUMNS / TERRAIN_COLUMNS
    levels = {'flat': MeshPlaneTerrainCfg(proportion=flat_share)}
    if not flat_only:
        levels.update(up=MeshInvertedPyramidStairsTerrainCfg(proportion=(1. - flat_share) / 2, **stairs),
                      down=MeshPyramidStairsTerrainCfg(proportion=(1. - flat_share) / 2, **stairs))
    generator = TerrainGeneratorCfg(size=(8., 8.), border_width=8., num_rows=TERRAIN_ROWS, num_cols=TERRAIN_COLUMNS, curriculum=True, seed=17,
        horizontal_scale=.1, vertical_scale=.005, slope_threshold=.75, use_cache=False, sub_terrains=levels)
    cfg.scene.ground = None
    cfg.scene.terrain = TerrainImporterCfg(prim_path='/World/ground', terrain_type='generator', terrain_generator=generator,
                                           max_init_terrain_level=1, collision_group=-1)
    cfg.scene.height_scanner = RayCasterCfg(prim_path='{ENV_REGEX_NS}/Robot/Geometry/root/pelvis_link',
        offset=RayCasterCfg.OffsetCfg(pos=(0., 0., 20.)), ray_alignment='yaw',
        pattern_cfg=patterns.GridPatternCfg(resolution=SCAN_RESOLUTION_M, size=list(SCAN_SIZE_M)),
        mesh_prim_paths=['/World/ground'], global_world_only=True, update_period=.02)
    cfg.events.reset = EventTermCfg(func=reset_on_terrain, mode='reset')
    cfg.terminations.fall.func = terrain_fall
