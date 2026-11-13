"""Scene-only Arena composition; import after SimulationApp startup.

No substitute embodiment or task is supplied here. The caller supplies Green
and the walk/collection task. The scanned wrench jaw is not articulated yet.
"""
from pathlib import Path


def make_scene(asset_directory, audit_path=None):
    import json
    from isaaclab.sim import MassPropertiesCfg
    from isaaclab_arena.assets.background import Background
    from isaaclab_arena.assets.object import Object
    from isaaclab_arena.assets.object_type import ObjectType
    from isaaclab_arena.assets.registries import AssetRegistry
    from isaaclab_arena.scene.scene import Scene
    from isaaclab_arena.utils.pose import Pose

    directory = Path(asset_directory).resolve()
    background = Background(name='factory', object_min_z=-.1,
                            usd_path=str(directory / 'factory.usda'))
    basket = Object(name='basket', object_type=ObjectType.RIGID,
                    usd_path=str(directory / 'basket.usda'),
                    initial_pose=Pose(position_xyz=(11.1, .65, .903)))
    assets, bounds, audit = [background, basket], [], {}
    for name, registry, y, mass in [
        ('banana', 'banana_ycb_robolab', -.80, .066),
        ('apple', 'apple_02_objaverse_robolab', -.45, .068),
        ('drill', 'cordless_drill_ycb_robolab', -.10, .895),
        ('adjustable_wrench', None, .25, .252),
    ]:
        if registry:
            item = AssetRegistry().get_asset_by_name(registry)(name=name)
        else:
            item = Object(name=name, object_type=ObjectType.RIGID,
                          usd_path=str(directory / 'adjustable_wrench.usda'))
        item.object_cfg.spawn.mass_props = MassPropertiesCfg(mass=mass)
        low, high = item.get_bounding_box().get_axis_aligned_bounds()
        low, high = low[0].tolist(), high[0].tolist()
        half = [(high[i] - low[i]) / 2 for i in range(3)]
        if half[0] >= .4 or y - half[1] <= -1.1 or y + half[1] >= .4:
            raise ValueError(f'{name}: measured bounds do not fit the work surface')
        if any(abs(y - other_y) <= half[1] + other_half for other_y, other_half in bounds):
            raise ValueError(f'{name}: initial bounds overlap another item')
        bounds.append((y, half[1]))
        audit[name] = dict(dimensions_m=[2 * h for h in half], mass_kg=mass,
                           usd_path=item.usd_path, registry_name=registry)
        item.set_initial_pose(Pose(position_xyz=(
            10.8 - (low[0] + high[0]) / 2, y - (low[1] + high[1]) / 2, .903 - low[2])))
        assets.append(item)
    if audit_path is not None:
        Path(audit_path).write_text(json.dumps(audit, indent=2) + '\n')
    return Scene(assets)


def builder_configuration():
    from isaaclab_arena.environments.arena_env_builder_cfg import ArenaEnvBuilderCfg

    # Arena's builder creates per-environment prims and enables collision filtering.
    # Its PhysX path uses replicate_physics=False; keep that upstream behavior.
    return ArenaEnvBuilderCfg(num_envs=100, env_spacing=16.0, solve_relations=False)
