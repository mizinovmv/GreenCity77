"""Track goals from native ball positions and filtered contacts with the assigned Green."""
from contextlib import contextmanager
from dataclasses import dataclass
from math import isfinite
from pathlib import Path

from .green_city_77_routes import BALL_RADIUS, BALL_X, GOAL_HALF_WIDTH, GOAL_HEIGHT, GOAL_X


BALLS_ROOT = '/World/green_city_77_Balls/'
BALL_COVER = Path(__file__).resolve().parent / 'assets' / 'classic_football.usdz'


def add_ball_cover(ball):
    cover = ball.GetStage().DefinePrim(ball.GetPath().AppendChild('Cover'), 'Xform')
    cover.GetReferences().AddReference(str(BALL_COVER), '/Football')


def spawn_classic_ball(prim_path, cfg, translation=None, orientation=None, **kwargs):
    from isaaclab.sim.spawners.shapes.shapes import spawn_sphere
    from pxr import UsdGeom

    ball = spawn_sphere(prim_path, cfg, translation, orientation, **kwargs)
    collider = ball.GetStage().GetPrimAtPath(ball.GetPath().AppendPath('geometry/mesh'))
    UsdGeom.Imageable(collider).MakeInvisible()
    add_ball_cover(ball)
    return ball


def ball_start(route):
    return BALL_X, route.start[1]+.11, BALL_RADIUS+.003


def spawn_balls(cfg, assignments):
    import isaaclab.sim as sim
    from isaaclab.assets import AssetBaseCfg

    for assignment in assignments:
        route = assignment.route
        if route.duty == 'football':
            setattr(cfg.scene, route.name, AssetBaseCfg(
                prim_path=BALLS_ROOT+route.name, collision_group=-1,
                init_state=AssetBaseCfg.InitialStateCfg(pos=ball_start(route)),
                spawn=sim.SphereCfg(radius=BALL_RADIUS, func=spawn_classic_ball, activate_contact_sensors=True,
                    rigid_props=sim.RigidBodyPropertiesCfg(linear_damping=.03, angular_damping=.02),
                    collision_props=sim.CollisionPropertiesCfg(),
                    mass_props=sim.MassPropertiesCfg(mass=.20),
                    physics_material=sim.RigidBodyMaterialCfg(static_friction=.31, dynamic_friction=.24))))


@dataclass
class BallScore:
    center_y: float
    xyz: tuple[float, float, float]
    force_n: float = 0.
    first_contact_s: float | None = None
    goal_s: float | None = None
    valid: bool = True
    orientation_xyzw: tuple[float, float, float, float] = (0., 0., 0., 1.)
    striking_foot: str | None = None

    def observe(self, t, position, ankle_force_n, orientation_xyzw=(0., 0., 0., 1.), foot=None):
        if not all(map(isfinite, (*position, *orientation_xyzw, ankle_force_n))):
            self.valid = False
            return
        self.force_n = max(ankle_force_n, self.force_n)
        if self.first_contact_s is None and ankle_force_n > 1.:
            self.first_contact_s = t
            self.striking_foot = foot
        x, y, z = position
        px, py, pz = self.xyz
        self.xyz = tuple(position)
        self.orientation_xyzw = tuple(orientation_xyzw)
        line = GOAL_X + BALL_RADIUS  # whole ball over the goal line
        if not (self.goal_s is None and self.first_contact_s is not None and px < line <= x):
            return
        alpha = (line-px)/(x-px)
        at_y, at_z = py+(y-py)*alpha, pz+(z-pz)*alpha
        if abs(at_y-self.center_y) <= GOAL_HALF_WIDTH-BALL_RADIUS and 0. <= at_z <= GOAL_HEIGHT-BALL_RADIUS:
            self.goal_s = t

    def report(self):
        if not self.valid:
            reason = 'nonfinite_ball_state'
        elif self.first_contact_s is None:
            reason = 'no_assigned_foot_contact'
        elif self.goal_s is None:
            reason = 'ball_did_not_cross_goal'
        else:
            reason = 'success'
        return dict(success=reason == 'success', reason=reason, first_contact_s=self.first_contact_s,
                    goal_s=self.goal_s, striking_foot=self.striking_foot, peak_ankle_force_n=round(self.force_n, 3), final_xyz=self.xyz)


@contextmanager
def observe_balls(env, assignments):
    import warp as wp
    from pxr import UsdPhysics

    sim = env.sim
    physics = sim.physics_manager.get_physics_sim_view()
    views = {}
    for index, assignment in enumerate(assignments):
        route = assignment.route
        if route.duty != 'football':
            continue
        path = BALLS_ROOT+route.name
        prefix = str(env.scene.env_prim_paths[index]) + '/Robot/'
        feet = [str(prim.GetPath()) for prim in env.scene.stage.Traverse()
                if str(prim.GetPath()).startswith(prefix) and prim.HasAPI(UsdPhysics.RigidBodyAPI)
                and prim.GetName() in ('left_ankle_roll_link', 'right_ankle_roll_link')]
        body = physics.create_rigid_body_view(path)
        if len(feet) != 2 or body.count != 1:
            raise RuntimeError(f'Missing native ball or ankle bodies for {route.name}')
        feet.sort()  # left, right
        contacts = physics.create_rigid_contact_view([path], filter_patterns=[feet], max_contact_data_count=32)
        views[route.name] = body, contacts
    scores = {a.route.name: BallScore(a.route.start[1], ball_start(a.route))
              for a in assignments if a.route.name in views}
    original_step = sim.step
    substep = 0

    def observe_step(*args, **kwargs):
        nonlocal substep
        original_step(*args, **kwargs)
        substep += 1
        dt = env.cfg.sim.dt
        for name, (body, contacts) in views.items():
            pose = wp.to_torch(body.get_transforms())[0].tolist()
            forces = wp.to_torch(contacts.get_normal_contact_force_matrix(dt=dt)).norm(dim=-1).reshape(-1)
            force = forces.amax().item()
            foot = ('left','right')[forces.argmax().item()] if len(forces) == 2 else None
            scores[name].observe(round(substep*dt, 6), pose[:3], force, pose[3:], foot)

    sim.step = observe_step
    try:
        yield scores
    finally:
        sim.step = original_step
