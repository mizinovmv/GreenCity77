"""Sirocco practice lanes. Local +X runs from the lower approach to the landing."""
import json
import math

from .street_slice import LAYOUT_PATH


def load_terrain():
    return json.loads(LAYOUT_PATH.with_name('green_city_terrain.json').read_text())


def terrain_boxes(spec, origin):
    """Place each slab by its top face so ramp endpoints meet adjoining landings."""
    thickness = 0.2
    for index, (lane, segments) in enumerate(spec['lanes'].items()):
        x = origin[0]
        y = origin[1] + index * spec['lane_pitch'] + spec['lane_width'] / 2
        for step, (length, entry, exit_height) in enumerate(segments):
            angle = math.atan2(exit_height - entry, length)
            size = (math.hypot(length, exit_height - entry), spec['lane_width'], thickness)
            pos = (x + length / 2 + thickness / 2 * math.sin(angle), y,
                   (entry + exit_height - thickness * math.cos(angle)) / 2)
            rot = (math.cos(angle / 2), 0., -math.sin(angle / 2), 0.)
            yield f'{lane}_{step}', size, pos, rot
            x += length


def apply_terrain(cfg, spec, origin, *, reverse=False, height_offset=0.):
    import isaaclab.sim as sim
    from isaaclab.assets import AssetBaseCfg

    material = sim.RigidBodyMaterialCfg(static_friction=spec['friction'], dynamic_friction=spec['friction'])
    for name, size, pos, rot in terrain_boxes(spec, origin):
        x, y, z = pos
        if reverse:
            x, y = -x, -y
            w, _, qy, _ = rot
            rot = (0., -qy, 0., w)
        pos = (x, y, z - height_offset)
        setattr(cfg.scene, f'terrain_{name}', AssetBaseCfg(
            prim_path='{ENV_REGEX_NS}/Terrain_' + name,
            spawn=sim.CuboidCfg(size=size, collision_props=sim.CollisionPropertiesCfg(), physics_material=material),
            init_state=AssetBaseCfg.InitialStateCfg(pos=pos, rot=rot)))
