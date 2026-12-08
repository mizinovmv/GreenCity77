"""Physical equipment for the Sirocco quay. Dimensions in metres and masses in kg."""
import json
import math

from .street_slice import LAYOUT_PATH


def apply_courtyard(cfg, *, probe_contacts=False, station=None):
    import isaaclab.sim as sim
    from isaaclab.sensors import ContactSensorCfg
    from isaaclab.assets import AssetBaseCfg, RigidObjectCfg

    spec = json.loads(LAYOUT_PATH.with_name('green_city_courtyard.json').read_text())
    if station:
        spec['origin_xy'] = [-v for v in spec['starts_xy'][station]]
    ox, oy = spec['origin_xy']
    collision = sim.CollisionPropertiesCfg()

    def place(name, shape, pos, rotation=(1., 0., 0., 0.), dynamic=False):
        asset = RigidObjectCfg if dynamic else AssetBaseCfg
        x, y, z = pos
        setattr(cfg.scene, 'quay_' + name, asset(
            prim_path='{ENV_REGEX_NS}/Quay_' + name, spawn=shape,
            init_state=asset.InitialStateCfg(pos=(ox+x, oy+y, z), rot=rotation)))

    def box(name, size, pos, rotation=(1., 0., 0., 0.)):
        place(name, sim.CuboidCfg(size=size, collision_props=collision), pos, rotation)

    def moving(name, shape, dimensions, mass, pos):
        place(name, shape(**dimensions, collision_props=collision, rigid_props=sim.RigidBodyPropertiesCfg(),
                          mass_props=sim.MassPropertiesCfg(mass=mass), activate_contact_sensors=True),
              pos, dynamic=True)

    box('floor', (6, 13, .2), (3, 6.5, -.1))
    goal = spec['soccer']
    x, y, h, w = (goal[key] for key in ('goal_x', 'center_y', 'height', 'width'))
    for idx, sign in enumerate((-1, 1)):
        box(f'goal_post_{idx}', (.05, .05, h), (x, y+sign*(w+.05)/2, h/2))
    box('crossbar', (.05, w+.1, .05), (x, y, h+.025))
    hoop = spec['basket']
    x, y, z = hoop['center']
    radius, thickness = hoop['radius'], hoop['rim_thickness']
    box('backboard', (.04, .85, .55), (x+radius+.06, y, z+.18))
    for idx in range(20):
        angle = idx * math.tau/20
        rot = (math.cos(angle/2), 0., 0., math.sin(angle/2))
        box(f'rim_{idx}', (thickness, 2*radius*math.tan(math.pi/20), thickness),
            (x+radius*math.cos(angle), y+radius*math.sin(angle), z), rot)
    for name, rules, point in [('football', goal, (2, 2)), ('basketball', hoop, (4, 6))]:
        moving(name, sim.SphereCfg, dict(radius=rules['ball_radius']), rules['ball_mass'],
               (*point, rules['ball_radius']))
    for idx, height in enumerate(spec['bars']['heights']):
        x = 1 + idx*2
        for post, dy in enumerate((-.6, .6)):
            box(f'post_{idx}_{post}', (.05, .05, height), (x, 8+dy, height/2))
        place(f'bar_{idx}', sim.CuboidCfg(size=(.04, 1.25, .04), collision_props=collision,
              rigid_props=sim.RigidBodyPropertiesCfg(kinematic_enabled=True), activate_contact_sensors=True),
              (x, 8, height))
    delivery = spec['delivery']
    x, y, z = delivery['pickup']
    size = delivery['parcel_size']
    table_h = z - size[2]/2
    box('pickup', (.7, .7, table_h), (x, y, table_h/2))
    moving('parcel', sim.CuboidCfg, dict(size=tuple(size)), delivery['parcel_mass'], (x, y, z))
    h = delivery['platform_height']
    box('landing', (3, 3, h), (4.5, 10.5, h/2))
    angle = math.atan2(h, 1)
    box('access_ramp', (math.hypot(1, h), .9, .08),
        (2.5+.04*math.sin(angle), 11.3, h/2-.04*math.cos(angle)),
        (math.cos(angle/2), 0., -math.sin(angle/2), 0.))
    box('receiver', (*delivery['receiver_size'], .01), (*delivery['receiver_xy'], h+.005))

    if probe_contacts:
        # A falling test mass loads a bar under gravity, independent of the robot.
        height = spec['bars']['heights'][0]
        moving('bar_load', sim.CuboidCfg, dict(size=(.15, .18, .08)), .5, (1., 8., height+.063))
        receiver_x, receiver_y = delivery['receiver_xy']
        cfg.scene.quay_parcel.init_state.pos = (ox+receiver_x, oy+receiver_y, h+.30)
    hands = ['{ENV_REGEX_NS}/Robot/' + side + '_hand_base_link' for side in ('left', 'right')]
    for name in ('bar_0', 'bar_1', 'parcel'):
        setattr(cfg.scene, 'touch_' + name, ContactSensorCfg(
            prim_path='{ENV_REGEX_NS}/Quay_' + name, filter_prim_paths_expr=(
                ['{ENV_REGEX_NS}/Quay_bar_load'] if probe_contacts and name.startswith('bar_') else hands), history_length=1))
    return spec
