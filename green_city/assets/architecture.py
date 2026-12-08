"""Road, paving, bevelled curb, glazed facades and public stairs."""
from random import Random
from math import atan2, degrees, hypot

from pxr import UsdGeom

from .geometry import Asset


SURFACES = {
    'road': ('asphalt', 2300.),
    'sidewalk': ('concrete', 2300.),
    'curb': ('terrazzo', 2400.),
    'plaza': ('tile', 2350.),
}


def surface(path, name, size):
    x, y, z = size
    material, density = SURFACES[name]
    asset = Asset(path, size, material, density * x * y * z)
    asset.box('/Asset/Collision/Surface', (0., 0., 0.), size)
    if name == 'curb':
        bevel = .012
        profile = [(-x/2, -z/2), (x/2, -z/2), (x/2, z/2),
                   (-x/2 + bevel, z/2), (-x/2, z/2 - bevel)]
        points = [(xx, yy, zz) for yy in (-y/2, y/2) for xx, zz in profile]
        faces = [(0, 1, 2, 3, 4), (9, 8, 7, 6, 5)]
        faces += [(i, i+5, (i+1) % 5 + 5, (i+1) % 5) for i in range(5)]
        asset.mesh('/Asset/Visual/Bevel', points, faces, material)
    else:
        depth = .014 if name in ('sidewalk', 'plaza') else .0
        asset.box('/Asset/Visual/Base', (0., 0., -depth / 2), (x, y, z - depth), material)
        if depth:
            nx, ny = round(x / 1.6), round(y / 1.6)
            dx, dy = x / nx, y / ny
            for i in range(nx):
                for j in range(ny):
                    tile = ('concrete' if (i + 3*j) % 7 == 0 else 'tile') if name == 'plaza' else material
                    asset.box(f'/Asset/Visual/Tile_{i}_{j}', (-x/2+(i+.5)*dx, -y/2+(j+.5)*dy, z/2-depth/2),
                              (dx - .012, dy - .012, depth), tile)
        elif name == 'road':
            rng = Random(492)
            for i in range(-6,7):
                for side in (-1,1):
                    start = 2.2*i-.47
                    for j in range(4):
                        span = rng.uniform(.16,.233)
                        asset.box(f'/Asset/Visual/Mark_{i+6}_{side+1}_{j}',
                                  (start+j*.24+span/2,side*8+rng.uniform(-.012,.012),z/2+.002),
                                  (span,rng.uniform(.067,.086),.002),'paint')
            for i in range(16):
                xx,yy=rng.uniform(-14,14),rng.choice((-1,1))*rng.uniform(6,13)
                extent=rng.uniform(.35,1.16)
                pts=[(xx+extent*dx,yy+dy,z/2+.001) for dx,dy in
                     ((-1,-.43),(.48,-.47),(1,-.28),(.96,.38),(-.77,.45),(-1.02,.15))]
                asset.mesh(f'/Asset/Visual/Repair_{i}',pts,[tuple(range(6))],'shadow')
    return asset.save()


def wall(path, name, size):
    depth, width, height = size
    lintel = name == 'wall_lintel'
    asset = Asset(path, (depth + .24, width, height + 5.2),
                  'coral' if lintel else 'concrete', (height + 5.2) * width * depth * 2200)
    vis = '/Asset/Visual'
    asset.box('/Asset/Collision/Wall', (0., 0., 0.), size)
    asset.box(f'{vis}/Lower', (0., 0., 0.), size, 'coral' if lintel else 'concrete')
    asset.box(f'{vis}/Upper', (0., 0., height/2+2.6), (depth, width, 5.2), 'terrazzo' if name=='wall_north' else 'coral')
    asset.box('/Asset/Collision/Upper', (0., 0., height/2+2.6), (depth, width, 5.2))
    if lintel:
        asset.box(f'{vis}/Fascia', (-depth/2-.024, 0., .07), (.05, width, .20), 'teal')
        asset.box(f'{vis}/Light', (-depth/2-.052, 0., .07), (.012, width*.65, .029), 'amber_light')
        for i, z in enumerate((height/2+1.32, height/2+3.92)):
            asset.box(f'{vis}/Recess_{i}',(-depth/2-.035,0.,z),(.06,.73*width,.98),'shadow')
            for l in range(10):
                asset.box(f'{vis}/Louver_{i}_{l}',(-depth/2-.078,0.,z-.42+l*.093),
                          (.042,.66*width,.046),'wood')
    else:
        for row, z in enumerate((.27, height/2 + 1.32, height/2 + 3.92)):
            asset.box(f'{vis}/Slab_{row}', (-.09, 0., z-.81), (depth+.18, width, .16), 'terrazzo')
            for i, y in enumerate((-width*.26, width*.26)):
                name = f'{vis}/Window_{row}_{i}'
                w = width*.40
                asset.box(f'{name}/Frame', (-depth/2-.028, y, z), (.06, w, 1.46), 'teal')
                asset.box(f'{name}/Glazing', (-depth/2-.062, y, z), (.014, w-.13, 1.32),
                          'amber_glass' if (i+row) % 3 == 0 else 'glass')
                asset.box(f'{name}/Mullion', (-depth/2-.077, y, z), (.022, .052, 1.39), 'teal')
                asset.box(f'{name}/Sill', (-depth/2-.095, y, z-.75), (.09, w+.08, .05), 'terrazzo')
        asset.box(f'{vis}/Cornice', (-.07, 0., height/2+5.12), (depth+.14, width, .16), 'terrazzo')
    return asset.save()


def stair(path, steps):
    x0, y0, z0, x1, y1, z1 = steps[0]
    width, length = y1-y0, x1-x0
    rise = steps[-1][5] - z0
    asset = Asset(path, (length, width, rise+1.), 'terrazzo',
                  2350 * sum((steps[i+1][0] - box[0] if i < len(steps)-1 else x1 - box[0])
                             * width * (box[5]-z0) for i, box in enumerate(steps)))
    for i, (left, _, _, _, _, top) in enumerate(steps):
        right = steps[i+1][0] if i < len(steps)-1 else x1
        center = ((left+right)/2-x0, width/2, (top-z0)/2)
        dims = (right-left, width, top-z0)
        asset.box(f'/Asset/Collision/Step_{i}', center, dims)
        asset.box(f'/Asset/Visual/Step_{i}', center, dims, 'terrazzo')
        asset.box(f'/Asset/Visual/Nose_{i}', (left-x0+.026, width/2, top-z0),
                  (.046, width-.03, .012), 'shadow')
    for side, y in enumerate((.09, width-.09)):
        stem = f'/Asset/Visual/Rail_{side}'
        posts = [(.10, .15), (steps[-1][0]-x0+.12, rise), (length-.10, rise)]
        for i, (x, z) in enumerate(posts):
            asset.cylinder(f'{stem}/Post_{i}', (x, y, z+.47), .026, .94, 'teal')
            asset.box(f'/Asset/Collision/Rail_{side}_Post_{i}', (x, y, z+.47), (.065, .065, .94))
        for i, ((a, az), (b, bz)) in enumerate(zip(posts, posts[1:])):
            asset.beam(f'{stem}/Top_{i}', (a, y, az+.94), (b, y, bz+.94), .038, 'teal')
            rail = asset.box(f'/Asset/Collision/Rail_{side}_Span_{i}',
                             ((a+b)/2, y, (az+bz)/2+.94), (hypot(b-a, bz-az), .075, .075))
            transform = UsdGeom.Xformable(rail)
            scale = transform.GetOrderedXformOps()[-1]
            rotation = transform.AddRotateYOp()
            rotation.Set(-degrees(atan2(bz-az, b-a)))
            transform.SetXformOpOrder([transform.GetOrderedXformOps()[0], rotation, scale])
    return asset.save()
