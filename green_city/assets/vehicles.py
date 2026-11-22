"""Poseable entry door and freight cart, plus the freestanding litter bin."""
from math import cos, sin, tau

from pxr import Gf, UsdPhysics

from .geometry import Asset


def hinge(asset, name, body0, body1, frame0, frame1, axis, limits=None):
    joint = UsdPhysics.RevoluteJoint.Define(asset.stage, f'/Asset/{name}')
    joint.CreateBody0Rel().SetTargets([body0.GetPath()])
    joint.CreateBody1Rel().SetTargets([body1.GetPath()])
    joint.CreateAxisAttr(axis)
    joint.CreateLocalPos0Attr(Gf.Vec3f(*frame0))
    joint.CreateLocalPos1Attr(Gf.Vec3f(*frame1))
    joint.CreateCollisionEnabledAttr(False)
    if limits is not None:
        joint.CreateLowerLimitAttr(limits[0])
        joint.CreateUpperLimitAttr(limits[1])
    return joint


def door(path, spec):
    width, height, thick = (spec[k] for k in ('width', 'height', 'thickness'))
    asset = Asset(path, (.33, width+.12, height+.08), 'coated steel and reeded glass', spec['mass_kg']+5.)
    frame = asset.rigid('/Asset/frame', (0., 0., 0.), 5.)
    offset = width / 2 + .04
    leaf = asset.rigid('/Asset/leaf', (0., offset, 0.), spec['mass_kg'])
    UsdPhysics.ArticulationRootAPI.Apply(frame)
    for name, y in (('HingeSide', 0.), ('LatchSide', width+.063)):
        asset.box(f'/Asset/frame/Collision/{name}', (0., y, 0.), (.09, .043, height))
        asset.box(f'/Asset/frame/Visual/{name}', (0., y, 0.), (.16, .045, height), 'teal')
    asset.box('/Asset/frame/Visual/Head', (0., offset, height/2+.022), (.16, width+.12, .045), 'teal')
    asset.box('/Asset/frame/Collision/Head', (0., offset, height/2+.022), (.11, width+.12, .04))
    asset.box('/Asset/leaf/Collision/Slab', (0., 0., 0.), (thick, width, height-.02))
    for i, y in enumerate((-.5*width+.04, .5*width-.04)):
        asset.box(f'/Asset/leaf/Visual/Stile_{i}', (0., y, 0.), (thick, .08, height-.02), 'teal')
    for i, (z, span) in enumerate(((-height/2+.16, .30), (-.075, .10), (height/2-.06, .10))):
        asset.box(f'/Asset/leaf/Visual/Rail_{i}', (0., 0., z), (thick, width, span), 'teal')
    for i, (z, span) in enumerate(((-.44, .70), (.459, .97))):
        asset.box(f'/Asset/leaf/Visual/Glazing_{i}', (0., 0., z), (.023, width-.16, span), 'amber_glass')
    for i, z in enumerate((-.75, .75)):
        asset.cylinder(f'/Asset/leaf/Visual/Knuckle_{i}', (-.025, -width/2+.012, z), .024, .12, 'steel')
    y = width/2-.125
    for i, z in enumerate((-.265, .055)):
        asset.beam(f'/Asset/leaf/Visual/HandlePost_{i}', (-.018, y, z), (-.108, y, z), .014, 'steel')
    asset.beam('/Asset/leaf/Visual/Pull', (-.108, y, -.275), (-.108, y, .065), .016, 'steel')
    asset.box('/Asset/leaf/Collision/Pull', (-.097, y, -.104), (.062, .041, .357))
    joint = hinge(asset, 'door_hinge', frame, leaf, (0., 0., 0.), (0., -offset, 0.), 'Z', spec['limit_deg'])
    drive = UsdPhysics.DriveAPI.Apply(joint.GetPrim(), 'angular')
    drive.CreateStiffnessAttr(0.)
    drive.CreateDampingAttr(float(spec['damping']))
    return asset.save()


def cart(path, spec):
    length, width, height = spec['size']
    radius, wheel_width, wheel_mass = .10, .075, 1.
    bottom = -height/2
    asset = Asset(path, spec['size'], 'coated steel and rubber', spec['mass_kg'])
    chassis = asset.rigid('/Asset/chassis', (0., 0., 0.), spec['mass_kg']-4*wheel_mass)
    UsdPhysics.ArticulationRootAPI.Apply(chassis)
    platform_z = bottom+2*radius+.075
    for group, material in (('Collision', None), ('Visual', 'teal')):
        asset.box(f'/Asset/chassis/{group}/Deck', (0., 0., platform_z), (length, width, .095), material)
    asset.box('/Asset/chassis/Visual/GripMat', (0., 0., platform_z+.05), (length-.055, width-.048, .009), 'rubber')
    push_z = height/2-.033
    x = -length/2+.055
    for i, y in enumerate((-.40*width, .40*width)):
        asset.beam(f'/Asset/chassis/Visual/Upright_{i}', (x, y, platform_z), (x, y, push_z), .023, 'teal')
        asset.box(f'/Asset/chassis/Collision/Upright_{i}', (x, y, (platform_z+push_z)/2),
                  (.049, .049, push_z-platform_z))
    asset.beam('/Asset/chassis/Visual/PushBar', (x, -.40*width, push_z), (x, .40*width, push_z), .031, 'rubber')
    asset.box('/Asset/chassis/Collision/PushBar', (x, 0., push_z), (.062, .80*width, .062))
    for i, (wx, wy) in enumerate((wx, wy) for wx in (-.34*length, .34*length) for wy in (-.405*width, .405*width)):
        pos = (wx, wy, bottom+radius)
        wheel = asset.rigid(f'/Asset/wheel_{i}', pos, wheel_mass)
        prefix = wheel.GetPath().pathString
        asset.cylinder(f'{prefix}/Collision/Tire', (0., 0., 0.), radius, wheel_width,
                       axis='Y', friction=spec['friction'])
        asset.cylinder(f'{prefix}/Visual/Tire', (0., 0., 0.), radius, wheel_width, 'rubber', axis='Y')
        asset.cylinder(f'{prefix}/Visual/Hub', (0., 0., 0.), .047, wheel_width+.009, 'steel', axis='Y')
        hinge(asset, f'wheel_hinge_{i}', chassis, wheel, pos, (0., 0., 0.), 'Y')
    return asset.save()


def litter_bin(path, spec):
    radius, height = spec['radius'], spec['height']
    asset = Asset(path, (2*radius, 2*radius, height), 'coated steel', spec['mass_kg'])
    body = asset.rigid('/Asset/body', (0., 0., 0.), spec['mass_kg'])
    stem = body.GetPath().pathString
    asset.cylinder(f'{stem}/Collision/Shell', (0., 0., 0.), radius, height, friction=spec['friction'])
    asset.cylinder(f'{stem}/Visual/Body', (0., 0., -.06), radius-.029, height-.14, 'graphite')
    for i in range(20):
        angle = tau * i / 20
        x, y = (radius-.019)*cos(angle), (radius-.019)*sin(angle)
        asset.cylinder(f'{stem}/Visual/Rib_{i}', (x, y, -.086), .017, height-.20, 'teal')
    for i, z in enumerate((-height/2+.035, height/2-.16, height/2-.026)):
        asset.cylinder(f'{stem}/Visual/Ring_{i}', (0., 0., z), radius, .052, 'teal' if i < 2 else 'graphite')
    asset.box(f'{stem}/Visual/Baffle', (.096, 0., height/2-.095), (.27, .29, .13), 'graphite')
    return asset.save()
