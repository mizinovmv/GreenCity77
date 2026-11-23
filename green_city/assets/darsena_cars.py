"""Parked coastal traffic, with rounded bodywork and separate tyre geometry."""
from math import cos, sin, tau

from .geometry import PALETTE


def shell(asset, path, sections, material):
    n = 20
    points = [(x, width*cos(i*tau/n), z+height*sin(i*tau/n))
              for x, width, z, height in sections for i in range(n)]
    faces = [(i+j*n, (i+1)%n+j*n, (i+1)%n+(j+1)*n, i+(j+1)*n)
             for j in range(len(sections)-1) for i in range(n)]
    faces += [tuple(reversed(range(n))), tuple(range(len(points)-n, len(points)))]
    mesh = asset.mesh(path, points, faces, material)
    # Quads follow the surface around the body. Subdivision softens the stamped panel edges.
    mesh.GetAttribute('subdivisionScheme').Set('catmullClark')
    return mesh


def parked_car(asset, name, x, y, hue, heading=0.):
    from pxr import UsdGeom

    path = '/Asset/Traffic/'+name
    root = asset.xform(path, (x, y, 0.))
    UsdGeom.Xformable(root).AddRotateZOp().Set(heading)
    asset.box(f'{path}/Collider', (0,0,.51), (4.18,1.83,.98))
    shell(asset,path+'/Coachwork',(
        (-2.19,.58,.59,.18),(-2.06,.83,.61,.22),(-1.66,.93,.58,.26),
        (-.90,.92,.55,.29),(.58,.90,.53,.28),(1.66,.90,.56,.24),
        (2.10,.74,.55,.19),(2.19,.64,.53,.14),
    ),hue)
    shell(asset,path+'/Windows',(
        (-1.47,.69,.80,.08),(-.94,.74,.97,.20),(-.45,.66,1.09,.23),
        (.39,.63,1.10,.22),(.83,.70,.92,.13),(1.07,.73,.81,.055),
    ),'blue_window')
    shell(asset,path+'/Roof',((-.94,.43,1.20,.045),(-.53,.57,1.26,.105),
                            (.27,.55,1.27,.10),(.68,.43,1.19,.050)),hue)
    for i, dx in enumerate((-1.34, 1.27)):
        for j, side in enumerate((-1, 1)):
            wheel = f'{path}/Wheel_{i}_{j}'
            asset.cylinder(wheel+'/Tyre',(dx,.83*side,.33),.331,.226,'rubber',axis='Y')
            asset.cylinder(wheel+'/Rim',(dx,.947*side,.33),.203,.026,'steel',axis='Y')
            asset.cylinder(wheel+'/Cap',(dx,.965*side,.33),.084,.032,'graphite',axis='Y')
            for k in range(5):
                a = k*tau/5
                asset.cylinder(wheel+f'/Bolt_{k}',(dx+.116*cos(a),side*.963,.33+.116*sin(a)),
                               .019,.022,'graphite',axis='Y')
    for j, side in enumerate((-1,1)):
        asset.box(f'{path}/Tail_{j}',(-2.104,side*.62,.626),(.082,.26,.075),'tail_light')
        asset.box(f'{path}/Headlamp_{j}',(2.073,side*.57,.636),(.10,.23,.084),'head_light')
        asset.box(f'{path}/Mirror_{j}',(.46,side*.80,1.02),(.19,.18,.09),hue)
        asset.beam(f'{path}/Trim_{j}',(-1.93,side*.81,.795),(1.87,side*.81,.76),.018,'steel')
    asset.box(path+'/Grille',(2.10,0,.49),(.085,.83,.14),'graphite')
    for k in range(5):
        asset.box(path+f'/GrilleStrip_{k}',(2.153,0,.444+.023*k),(.02,.78,.008),'steel')


def street_traffic(asset):
    PALETTE.update({
        'lagoon_paint': ((.026,.20,.26),.18,.46), 'shell_paint': ((.66,.58,.43),.24,.27),
        'oxblood_paint': ((.41,.033,.030),.23,.42),
        'tail_light': ((.66,.032,.012),.23,.08), 'head_light': ((.86,.76,.53),.22,.10),
    })
    for name, x, y, hue, yaw in (
        ('Lagoon', -45.6, -4.15, 'lagoon_paint', 0),
        ('Oxblood', -23.4, 3.88, 'oxblood_paint', 180),
        ('Shell', -5.9, -4.15, 'shell_paint', 0),
    ):
        parked_car(asset, name, x, y, hue, yaw)
