"""Measured layout of the original 30x30 m street slice and its physics profiles."""
import hashlib
import json
from pathlib import Path

LAYOUT_PATH = Path(__file__).resolve().parents[1] / 'configs' / 'green_city_slice.json'
ASSETS_PATH = LAYOUT_PATH.with_name('green_city_assets.json')
REVIEWS_PATH = LAYOUT_PATH.with_name('green_city_reviews.json')
REQUIRED_BOXES = ('road', 'sidewalk', 'curb', 'plaza', 'stair_1', 'stair_4')
REQUIRED_OBJECTS = ('door', 'bin', 'cart')
PROFILES = ('simplified', 'base', 'detailed')


def load_layout(path=LAYOUT_PATH, assets_path=ASSETS_PATH):
    layout = json.loads(Path(path).read_text())
    layout['dressing'] = json.loads(Path(assets_path).read_text())
    problems = validate_layout(layout)
    if problems:
        raise ValueError(f'Invalid city slice: {problems}')
    return layout


def validate_layout(layout):
    """Return measurable geometry problems. The route must be continuous and walkable."""
    problems = []
    boxes, (size_x, size_y) = layout.get('boxes', {}), layout.get('size_m', (0, 0))
    problems += [f'missing:{name}' for name in REQUIRED_BOXES if name not in boxes]
    problems += [f'missing:{name}' for name in REQUIRED_OBJECTS if name not in layout]
    if (size_x, size_y) != (30, 30):
        problems.append('size_not_30x30')
    for name, box in boxes.items():
        if any(box[i] >= box[i + 3] for i in range(3)):
            problems.append(f'empty_box:{name}')
        if box[0] < -size_x / 2 or box[3] > size_x / 2 or box[1] < -size_y / 2 or box[4] > size_y / 2:
            problems.append(f'outside_slice:{name}')
    if problems:
        return problems
    side, curb, top = boxes['sidewalk'], boxes['curb'], boxes['plaza']
    if side[3] != curb[0] or curb[3] != top[0]:
        problems.append('route_gap')
    if abs(curb[5] - side[5] - layout['route']['curb_height_m']) > 1e-9 or curb[5] != top[5]:
        problems.append('curb_height')
    x, y = layout['start_xy']
    if not (side[0] < x < side[3] and side[1] < y < side[4]):
        problems.append('start_off_sidewalk')
    half_width = layout['route'].get('half_width_m', .6)
    finish = layout['route'].get('finish_x_m', 11.75)
    if (half_width <= 0 or not curb[3] < finish <= top[3]
            or any(y-half_width < box[1] or y+half_width > box[4] for box in (side, curb, top))):
        problems.append('route_off_support')
    corridor = (x, y-half_width, finish, y+half_width)

    def blocks_route(box):
        for support in (side, curb, top):
            if (max(box[0], corridor[0], support[0]) < min(box[3], corridor[2], support[3])
                    and box[1] < corridor[3] and box[4] > corridor[1]
                    and box[5] > support[5] and box[2] < support[5] + 2.):
                return True
        return False

    for name, box in boxes.items():
        if name not in ('road', 'sidewalk', 'curb', 'plaza') and blocks_route(box):
            problems.append(f'route_blocked:{name}')
    dressing = layout.get('dressing', {})
    obstacles = {}
    for name, (model, center) in dressing.get('placements', {}).items():
        spec = dressing.get('models', {}).get(model)
        if spec is None:
            problems.append(f'unknown_model:{name}')
        else:
            obstacles[name] = centered_bounds(center, spec['size'], floor_origin=True)
    for name in ('bin', 'cart', 'curb_probe'):
        spec = layout.get(name)
        if spec:
            size = (2*spec['radius'], 2*spec['radius'], spec['height']) if name == 'bin' else spec['size']
            obstacles[name] = centered_bounds(spec['center'], size)
    door = layout['door']
    dx, dy = door['hinge_xy']
    swing = door['width'] + .12
    obstacles['door'] = (dx-swing, dy-.27, door['base_z'], dx+.12, dy+swing, door['base_z']+door['height']+.05)
    for name, box in obstacles.items():
        if box[0] < -size_x/2 or box[3] > size_x/2 or box[1] < -size_y/2 or box[4] > size_y/2:
            problems.append(f'outside_slice:{name}')
        if blocks_route(box):
            problems.append(f'route_blocked:{name}')
    if set(layout.get('profiles', ())) != set(PROFILES):
        problems.append('profiles')
    return problems


def centered_bounds(center, size, *, floor_origin=False):
    x, y, z = center
    length, width, height = size
    bottom = z if floor_origin else z-height/2
    return (x-length/2, y-width/2, bottom, x+length/2, y+width/2, bottom+height)


def world_center(layout, center):
    """Slice coordinates to world coordinates. Green spawns at the world origin."""
    x, y = layout['start_xy']
    return center[0] - x, center[1] - y, center[2]


def box_pose(layout, box):
    size = tuple(round(box[i + 3] - box[i], 6) for i in range(3))
    return size, world_center(layout, [(box[i] + box[i + 3]) / 2 for i in range(3)])


def scene_inventory(layout):
    """Composition for the license registry: every material here is authored in this repository."""
    architecture = 'green_city/assets/architecture.py'
    vehicles = 'green_city/assets/vehicles.py'
    furnishings = 'green_city/assets/furnishings.py'
    authors = {name: architecture for name in layout['boxes'] if not name.startswith('stair_')}
    authors['stairs'] = architecture
    authors.update((name, vehicles) for name in REQUIRED_OBJECTS)
    authors.update((name, furnishings) for name in layout['dressing']['placements'])
    authors['curb_probe'] = 'green_city/street_slice.py'
    return {'items': [
        dict(id=name, path=f'{source}#{name}', origin='original', author=layout['author'],
             source=source, generator=source)
        for name, source in authors.items()
    ]}


def scene_digest(layout_path=LAYOUT_PATH, assets_path=ASSETS_PATH):
    digest = hashlib.sha256()
    module = Path(__file__).parent
    paths = (layout_path, assets_path, LAYOUT_PATH.with_name('green_city_textures.json'),
             module/'lighting.py', module/'view_city.py', *sorted((module/'assets').glob('*.py')))
    for path in paths:
        digest.update(Path(path).read_bytes())
    return digest.hexdigest()


def reviewed_inventory(layout, reviews_path=REVIEWS_PATH, digest=None):
    """Attach a person's review only while it matches the exact scene configuration."""
    inventory = scene_inventory(layout)
    review = json.loads(Path(reviews_path).read_text()).get(layout['name'])
    if review and review.get('scene_sha256') == (digest or scene_digest()):
        inventory['visual_review'] = review
    return inventory


def apply_city_scene(cfg, layout, profile_name, asset_root, *, visuals=False):
    """Replace flat ground with the same USD placements across all profiles."""
    import isaaclab.sim as sim
    from isaaclab.actuators import ImplicitActuatorCfg
    from isaaclab.assets import ArticulationCfg, AssetBaseCfg, RigidObjectCfg
    from isaaclab.sensors import ContactSensorCfg
    from isaaclab_physx.sim.schemas import PhysxCollisionCfg

    from .assets.pack import placements

    profile = layout['profiles'][profile_name]
    collision = PhysxCollisionCfg(contact_offset=profile['contact_offset_m'], rest_offset=profile['rest_offset_m'])
    cfg.scene.ground = None

    def usd(asset, **kwargs):
        return sim.UsdFileCfg(usd_path=str(asset_root / f'{asset}.usda'), make_uninstanceable=True,
                              collision_props=collision, **kwargs)

    for name, asset, center in placements(layout):
        if name == 'bin':
            cfg.scene.city_bin = RigidObjectCfg(
                prim_path='{ENV_REGEX_NS}/Bin', spawn=usd(asset),
                init_state=RigidObjectCfg.InitialStateCfg(pos=center))
        elif name == 'cart':
            cfg.scene.city_cart = ArticulationCfg(
                prim_path='{ENV_REGEX_NS}/Cart', spawn=usd(asset),
                init_state=ArticulationCfg.InitialStateCfg(pos=center, joint_pos={}),
                actuators={'wheels': ImplicitActuatorCfg(joint_names_expr=['wheel_hinge_.*'],
                                                        stiffness=0., damping=0.)})
        elif name == 'door':
            cfg.scene.city_door = ArticulationCfg(
                prim_path='{ENV_REGEX_NS}/Door',
                spawn=usd(asset, articulation_props=sim.ArticulationRootPropertiesCfg(fix_root_link=True)),
                init_state=ArticulationCfg.InitialStateCfg(pos=center),
                actuators={'hinge': ImplicitActuatorCfg(joint_names_expr=['door_hinge'], stiffness=0.,
                                                        damping=float(layout['door']['damping']), effort_limit_sim=500.)})
        else:
            setattr(cfg.scene, f'city_{name}', AssetBaseCfg(
                prim_path=f'/World/city/{name}', collision_group=-1, spawn=usd(asset),
                init_state=AssetBaseCfg.InitialStateCfg(pos=center)))

    if visuals:
        cfg.scene.city_surroundings = AssetBaseCfg(prim_path='/World/Surroundings',
            spawn=sim.UsdFileCfg(usd_path=str(asset_root / 'surroundings.usda')))

    probe = layout['curb_probe']
    cfg.scene.city_probe = RigidObjectCfg(
        prim_path='{ENV_REGEX_NS}/CurbProbe',
        init_state=RigidObjectCfg.InitialStateCfg(pos=world_center(layout, probe['center'])),
        spawn=sim.CuboidCfg(size=tuple(probe['size']), activate_contact_sensors=True,
                            rigid_props=sim.RigidBodyPropertiesCfg(),
                            mass_props=sim.MassPropertiesCfg(mass=probe['mass_kg']),
                            collision_props=collision, visible=False,
                            physics_material=sim.RigidBodyMaterialCfg(static_friction=probe['friction'],
                                                                      dynamic_friction=probe['friction'])))
    cfg.scene.city_probe_contact = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/CurbProbe', history_length=1)
