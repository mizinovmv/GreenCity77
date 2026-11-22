"""Measured layout of the original 30x30 m street slice and its physics profiles."""
import json
from pathlib import Path

LAYOUT_PATH = Path(__file__).resolve().parents[1] / 'configs' / 'green_city_slice.json'
REQUIRED_BOXES = ('road', 'sidewalk', 'curb', 'plaza', 'stair_1', 'stair_4')
REQUIRED_OBJECTS = ('door', 'bin', 'cart')
PROFILES = ('simplified', 'base', 'detailed')


def load_layout(path=LAYOUT_PATH):
    layout = json.loads(Path(path).read_text())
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
    corridor = (side[0], -.6, top[3], .6)
    for name, box in boxes.items():
        blocks_route = box[2] >= top[5] - 1e-9 and box[0] < 13 and box[0] < corridor[2] and box[3] > corridor[0] and box[1] < corridor[3] and box[4] > corridor[1]
        if blocks_route:
            problems.append(f'route_blocked:{name}')
    for name in ('bin', 'cart', 'curb_probe'):
        center = layout.get(name, {}).get('center')
        if center and abs(center[1]) < 1.:
            problems.append(f'route_blocked:{name}')
    if set(layout.get('profiles', ())) != set(PROFILES):
        problems.append('profiles')
    return problems


def world_center(layout, center):
    """Slice coordinates to world coordinates. Green spawns at the world origin."""
    x, y = layout['start_xy']
    return center[0] - x, center[1] - y, center[2]


def box_pose(layout, box):
    size = tuple(round(box[i + 3] - box[i], 6) for i in range(3))
    return size, world_center(layout, [(box[i] + box[i + 3]) / 2 for i in range(3)])


def scene_inventory(layout):
    """Composition for the license registry: every material here is authored in this repository."""
    names = [*layout['boxes'], *REQUIRED_OBJECTS]
    return {'items': [dict(id=name, path=f"configs/green_city_slice.json#{name}", origin='original',
                           author=layout['author'], source='configs/green_city_slice.json') for name in names]}


def write_door_usd(path, layout):
    """Fixed frame and a hinged leaf as one small articulation."""
    from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics
    door = layout['door']
    stage = Usd.Stage.CreateNew(str(path))
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    UsdGeom.SetStageMetersPerUnit(stage, 1.)
    root = UsdGeom.Xform.Define(stage, '/Door').GetPrim()
    stage.SetDefaultPrim(root)

    def body(name, size, position, mass):
        xform = UsdGeom.Xform.Define(stage, f'/Door/{name}')
        xform.AddTranslateOp().Set(Gf.Vec3d(*position))
        UsdPhysics.RigidBodyAPI.Apply(xform.GetPrim())
        UsdPhysics.MassAPI.Apply(xform.GetPrim()).CreateMassAttr(mass)
        cube = UsdGeom.Cube.Define(stage, f'/Door/{name}/shape')
        cube.CreateSizeAttr(1.)
        cube.AddScaleOp().Set(Gf.Vec3f(*size))
        UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
        return xform.GetPrim()

    height = door['height']
    frame = body('frame', (.06, .06, height), (0., 0., 0.), 5.)
    leaf = body('leaf', (door['thickness'], door['width'], height - .02), (0., door['width'] / 2 + .04, 0.), door['mass_kg'])
    UsdPhysics.ArticulationRootAPI.Apply(frame)
    hinge = UsdPhysics.RevoluteJoint.Define(stage, '/Door/door_hinge')
    hinge.CreateBody0Rel().SetTargets([frame.GetPath()])
    hinge.CreateBody1Rel().SetTargets([leaf.GetPath()])
    hinge.CreateAxisAttr('Z')
    hinge.CreateLocalPos1Attr(Gf.Vec3f(0., -door['width'] / 2 - .04, 0.))
    hinge.CreateLowerLimitAttr(door['limit_deg'][0])
    hinge.CreateUpperLimitAttr(door['limit_deg'][1])
    drive = UsdPhysics.DriveAPI.Apply(hinge.GetPrim(), 'angular')
    drive.CreateStiffnessAttr(0.)
    drive.CreateDampingAttr(float(door['damping']))
    stage.GetRootLayer().Save()
    return Sdf.Path('/Door')


def apply_city_scene(cfg, layout, profile_name, door_usd):
    """Replace flat ground with the slice. Every profile uses the same placement."""
    import isaaclab.sim as sim
    from isaaclab.actuators import ImplicitActuatorCfg
    from isaaclab.assets import ArticulationCfg, AssetBaseCfg, RigidObjectCfg
    from isaaclab.sensors import ContactSensorCfg
    from isaaclab_physx.sim.schemas import PhysxCollisionCfg
    profile = layout['profiles'][profile_name]
    collision = PhysxCollisionCfg(contact_offset=profile['contact_offset_m'], rest_offset=profile['rest_offset_m'])
    cfg.scene.ground = None
    colors = {'road': (.16, .17, .19), 'sidewalk': (.55, .55, .52), 'curb': (.72, .71, .67), 'plaza': (.48, .5, .47)}
    for name, box in layout['boxes'].items():
        size, center = box_pose(layout, box)
        color = colors.get(name, (.62, .46, .36) if name.startswith('wall') else (.6, .6, .58))
        setattr(cfg.scene, f'city_{name}', AssetBaseCfg(prim_path=f'/World/city/{name}', collision_group=-1,
            spawn=sim.CuboidCfg(size=size, collision_props=collision,
                                visual_material=sim.PreviewSurfaceCfg(diffuse_color=color)),
            init_state=AssetBaseCfg.InitialStateCfg(pos=center)))

    def rigid(spec, shape, activate=False, **dims):
        return RigidObjectCfg(prim_path=f"{{ENV_REGEX_NS}}/{shape}", init_state=RigidObjectCfg.InitialStateCfg(pos=world_center(layout, spec['center'])),
            spawn=(sim.CylinderCfg if 'radius' in dims else sim.CuboidCfg)(**dims, activate_contact_sensors=activate,
                rigid_props=sim.RigidBodyPropertiesCfg(), mass_props=sim.MassPropertiesCfg(mass=spec['mass_kg']), collision_props=collision,
                physics_material=sim.RigidBodyMaterialCfg(static_friction=spec['friction'], dynamic_friction=spec['friction'])))

    cfg.scene.city_bin = rigid(layout['bin'], 'Bin', radius=layout['bin']['radius'], height=layout['bin']['height'], axis='Z')
    cfg.scene.city_cart = rigid(layout['cart'], 'Cart', size=tuple(layout['cart']['size']))
    cfg.scene.city_probe = rigid(layout['curb_probe'], 'CurbProbe', activate=True, size=tuple(layout['curb_probe']['size']))
    cfg.scene.city_probe_contact = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/CurbProbe', history_length=1)
    door = layout['door']
    cfg.scene.city_door = ArticulationCfg(prim_path='{ENV_REGEX_NS}/Door', spawn=sim.UsdFileCfg(usd_path=str(door_usd),
            articulation_props=sim.ArticulationRootPropertiesCfg(fix_root_link=True)),
        init_state=ArticulationCfg.InitialStateCfg(pos=world_center(layout, [*door['hinge_xy'], door['base_z'] + door['height'] / 2])),
        actuators={'hinge': ImplicitActuatorCfg(joint_names_expr=['door_hinge'], stiffness=0., damping=float(door['damping']), effort_limit_sim=500.)})
