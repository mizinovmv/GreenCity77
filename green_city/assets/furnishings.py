"""Original coastal street furniture and other small props."""
from math import cos, sin, tau

from .geometry import Asset


def bench(asset):
    for i, x in enumerate((-.74, .74)):
        asset.box(f'/Asset/Visual/Leg_{i}', (x, 0., .23), (.085, .56, .46), 'teal')
        asset.beam(f'/Asset/Visual/Upright_{i}', (x, .22, .31), (x, .29, .89), .031, 'teal')
    for i in range(5):
        asset.box(f'/Asset/Visual/Seat_{i}', (0., -.236 + .103*i, .46), (1.80, .087, .055), 'wood')
    for i in range(3):
        asset.box(f'/Asset/Visual/Back_{i}', (0., .267, .63 + .112*i), (1.80, .058, .086), 'wood')
    asset.box('/Asset/Collision/Base', (0., 0., .22), (1.55, .55, .44))
    asset.box('/Asset/Collision/Seat', (0., -.028, .46), (1.80, .50, .055))
    asset.box('/Asset/Collision/Back', (0., .267, .74), (1.80, .075, .32))


def lamp(asset):
    asset.cylinder('/Asset/Collision/Post', (0., 0., 1.55), .09, 3.10)
    asset.cylinder('/Asset/Visual/Base', (0., 0., .10), .11, .20, 'graphite')
    asset.cylinder('/Asset/Visual/Post', (0., 0., 1.46), .037, 2.82, 'teal')
    asset.cylinder('/Asset/Visual/Diffuser', (0., 0., 2.96), .14, .23, 'amber_light')
    for i in range(4):
        angle=tau*i/4
        asset.beam(f'/Asset/Visual/Cage_{i}',(.132*cos(angle),.132*sin(angle),2.83),
                   (.132*cos(angle),.132*sin(angle),3.08),.012,'graphite')
    for i,(r,z) in enumerate(((.104,.23),(.079,.27),(.061,2.79))):
        asset.cylinder(f'/Asset/Visual/Collar_{i}',(0,0,z),r,.045,'steel')
    for i, z in enumerate((2.84, 3.08)):
        asset.cylinder(f'/Asset/Visual/Cap_{i}', (0., 0., z), .18, .04, 'graphite')


def planter(asset):
    asset.cylinder('/Asset/Collision/Pot', (0., 0., .28), .45, .56)
    asset.cylinder('/Asset/Visual/Pot', (0., 0., .26), .42, .52, 'coral')
    asset.cylinder('/Asset/Visual/Lip', (0., 0., .51), .45, .075, 'terrazzo')
    asset.cylinder('/Asset/Visual/Soil', (0., 0., .551), .385, .012, 'soil')
    for i in range(43):
        angle = i*2.39996
        u,v = cos(angle),sin(angle)
        outer = i/42
        reach = .14+.44*outer
        height = 1.11-.52*outer+.055*sin(7*i)
        points,faces=[],[]
        for j in range(11):
            t=j/10
            r=.025+reach*t**1.36
            z=.55+height*(sin(t*1.6)-.32*outer*t**3)
            width=.048*(.04+sin(t*3.07)**.85)
            for side in (-1,0,1):
                points.append((r*u-v*width*side,r*v+u*width*side,z+(.017 if side==0 else 0)))
            if j:
                k=3*j
                faces.extend(((k-3,k,k+1,k-2),(k-2,k+1,k+2,k-1)))
        mesh=asset.mesh(f'/Asset/Visual/Leaf_{i}',points,faces,'young_leaf' if i%7==0 else 'leaf')
        mesh.GetAttribute('doubleSided').Set(True)


def guardrail(asset):
    for i, x in enumerate((-1.43, 0., 1.43)):
        asset.box(f'/Asset/Visual/Foot_{i}', (x, 0., .030), (.18, .21, .06), 'terrazzo')
        asset.box(f'/Asset/Visual/Post_{i}', (x, 0., .56), (.078, .093, 1.12), 'teal')
    for i, z in enumerate((.34, .62, .89, 1.10)):
        asset.beam(f'/Asset/Visual/Rail_{i}', (-1.5, 0., z), (1.5, 0., z),
                   .04 if i == 3 else .021, 'teal' if i == 3 else 'steel')
    asset.box('/Asset/Collision/Barrier', (0., 0., .55), (3., .10, 1.1))


def sign(asset):
    asset.box('/Asset/Collision/Sign', (0., 0., .40), (.13, .69, .80))
    asset.box('/Asset/Visual/Panel', (0., 0., .40), (.105, .65, .77), 'teal')
    asset.box('/Asset/Visual/Inset', (-.06, 0., .40), (.022, .53, .64), 'coral')
    asset.cylinder('/Asset/Visual/Sun', (-.075, -.08, .50), .135, .025, 'amber_light', axis='X')
    for i, (y, z) in enumerate(((.065, .29), (.015, .22))):
        asset.box(f'/Asset/Visual/Wave_{i}', (-.088, y, z), (.022, .26, .030), 'cyan_light')


def parcel(asset):
    x, y, z = asset.stage.GetDefaultPrim().GetCustomDataByKey('dimensions_m')
    asset.box('/Asset/Collision/Parcel', (0., 0., z/2), (x, y, z))
    asset.box('/Asset/Visual/Cardboard', (0., 0., z/2), (x, y, z), 'kraft')
    asset.box('/Asset/Visual/TopTape', (0., 0., z+.002), (x, .065, .004), 'tape')
    for i, xx in enumerate((-.5*x, .5*x)):
        asset.box(f'/Asset/Visual/EndTape_{i}', (xx, 0., z*.78), (.003, .065, z*.44), 'tape')


def water(asset):
    x, y, z = asset.stage.GetDefaultPrim().GetCustomDataByKey('dimensions_m')
    asset.box('/Asset/Collision/Quay', (0., -y/2+.30, -.103), (x, .60, .20))
    asset.box('/Asset/Visual/Quay', (0., -y/2+.30, -.103), (x, .60, .20), 'terrazzo')


BUILDERS = {fn.__name__: fn for fn in (bench, lamp, planter, guardrail, sign, parcel, water)}


def furniture(path, spec):
    asset = Asset(path, spec['size'], spec['material'], spec['mass_kg'])
    BUILDERS[spec['asset']](asset)
    return asset.save()
