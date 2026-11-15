"""Native derived assembly. Import only after Kit startup; never edit source layers."""
import os
from pxr import Gf, Sdf, UsdGeom, UsdPhysics, PhysxSchema
from isaaclab.sim.utils import get_current_stage, find_matching_prims, clone
from green_arena.embodiment import spawn_green
from .motor import load_profile


def body(stage, path, matrix, mass, inertia, shape, dimensions):
    link = UsdGeom.Xform.Define(stage, path)
    link.AddTransformOp().Set(matrix)
    UsdPhysics.RigidBodyAPI.Apply(link.GetPrim())
    PhysxSchema.PhysxContactReportAPI.Apply(link.GetPrim()).CreateThresholdAttr(0.)
    props = UsdPhysics.MassAPI.Apply(link.GetPrim())
    props.CreateMassAttr(mass)
    props.CreateCenterOfMassAttr(Gf.Vec3f(0))
    props.CreateDiagonalInertiaAttr(Gf.Vec3f(*inertia))
    props.CreatePrincipalAxesAttr(Gf.Quatf(1))
    collider = shape.Define(stage, path + '/collision')
    if shape == UsdGeom.Cylinder:
        collider.CreateRadiusAttr(dimensions[0])
        collider.CreateHeightAttr(dimensions[1])
        collider.CreateAxisAttr('Y')
    else:
        collider.CreateSizeAttr(1.)
        collider.AddScaleOp().Set(Gf.Vec3f(*dimensions))
    collider.CreateDisplayColorAttr([Gf.Vec3f(.12, .3, .8)])
    UsdPhysics.CollisionAPI.Apply(collider.GetPrim())
    return link


def connect(stage, path, first, second, offset, revolute=False):
    cls = UsdPhysics.RevoluteJoint if revolute else UsdPhysics.FixedJoint
    joint = cls.Define(stage, path)
    if first:
        joint.CreateBody0Rel().SetTargets([Sdf.Path(first)])
    joint.CreateBody1Rel().SetTargets([Sdf.Path(second)])
    joint.CreateLocalPos0Attr(Gf.Vec3f(*offset))
    joint.CreateLocalPos1Attr(Gf.Vec3f(0))
    if revolute:
        joint.CreateAxisAttr('Y')  # No limits authored: true continuous hub.
    return joint


def wheel(stage, root, name, parent, matrix, offset, p):
    m, r, w = p['wheel_mass_kg'], p['radius_m'], p['width_m']
    inertia = (m * (3*r*r+w*w)/12, m*r*r/2, m * (3*r*r+w*w)/12)
    path = root + '/' + name
    body(stage, path, matrix, m, inertia, UsdGeom.Cylinder, (r, w))
    connect(stage, root + '/Physics/' + name + '_joint', parent, path, offset, True)
    material = UsdPhysics.MaterialAPI.Apply(stage.DefinePrim(path + '/material', 'Material'))
    material.CreateStaticFrictionAttr(p['friction'])
    material.CreateDynamicFrictionAttr(p['friction'])
    material.CreateRestitutionAttr(0.)
    from pxr import UsdShade
    UsdShade.MaterialBindingAPI.Apply(stage.GetPrimAtPath(path + '/collision')).Bind(
        UsdShade.Material(material.GetPrim()), materialPurpose='physics')


def spawn_wheels(prim_path, cfg, translation=None, orientation=None):
    prim = spawn_green(prim_path, cfg, translation, orientation)
    stage = get_current_stage()
    p = load_profile(os.environ['GREEN_WHEEL_PROFILE'])
    for instance in find_matching_prims(prim_path):
        add_wheels(stage, instance, p)
    return prim


def add_wheels(stage, prim, p):
    from pxr import Usd
    prim_path = str(prim.GetPath())
    for side in ('left', 'right'):
        matches = [link for link in Usd.PrimRange(prim) if link.GetName() == side + '_ankle_roll_link' and link.HasAPI(UsdPhysics.RigidBodyAPI)]
        foot = matches[0] if len(matches) == 1 else None
        if not foot:
            raise ValueError('Audited ankle link missing')
        transform, _ = UsdGeom.XformCache().ComputeRelativeTransform(foot, prim)
        offset = Gf.Vec3d(*p['axle_offset_m'])
        adapter_offset = offset / 2
        adapter = prim_path + '/' + side + '_wheel_adapter'
        size, mass = p['adapter_size_m'], p['adapter_mass_kg']
        inertia = [mass * (size[(i+1)%3]**2 + size[(i+2)%3]**2)/12 for i in range(3)]
        body(stage, adapter, Gf.Matrix4d().SetTranslate(adapter_offset) * transform,
             mass, inertia, UsdGeom.Cube, size)
        connect(stage, prim_path + '/Physics/' + side + '_adapter_fixed', str(foot.GetPath()),
                adapter, adapter_offset)
        wheel(stage, prim_path, side + '_wheel', adapter,
              Gf.Matrix4d().SetTranslate(offset) * transform, offset / 2, p)


@clone
def spawn_bench(prim_path, cfg, translation=None, orientation=None):
    """Visible fixed axle ONLY for analytic motor impulse; never connected to Green."""
    stage = get_current_stage()
    p = load_profile(os.environ['GREEN_WHEEL_PROFILE'])
    root = UsdGeom.Xform.Define(stage, prim_path)
    root.AddTranslateOp().Set(Gf.Vec3d(*(translation or (0., 0., 0.))))
    UsdPhysics.ArticulationRootAPI.Apply(root.GetPrim())
    anchor = prim_path + '/BenchAnchor'
    body(stage, anchor, Gf.Matrix4d(1), 1., (.01, .01, .01), UsdGeom.Cube, (.1, .1, .1))
    connect(stage, prim_path + '/Physics/BenchWorldFixture', None, anchor, translation or (0., 0., 0.))
    wheel(stage, prim_path, 'bench_wheel', anchor, Gf.Matrix4d(1), (0., 0., 0.), p)
    return root.GetPrim()
