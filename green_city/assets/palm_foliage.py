"""Shaded plant geometry shared by the waterfront palms."""

import math
from random import Random

from pxr import Gf, Sdf, UsdGeom, UsdShade

from .geometry import PALETTE
from .green_city_77_details import Details


PLANTER_SURFACES = {
    'planter_terracotta': ((.48, .21, .11), .68, .0),
    'planter_trunk': ((.17, .115, .064), .81, .0),
    'planter_frond': ((.055, .22, .055), .43, .0),
    'planter_frond_new': ((.145, .30, .055), .38, .0),
}


def palm_leaflet(origin, along, side, span, sweep, width, colour, maturity, *, rise=.04):
    """Build a tapered, folded blade with a raised midrib and a drooping tip."""
    x, y, z = origin
    dx, dy = along
    points, colours = [origin], [colour]
    for t in (.18, .38, .61, .81):
        advance = sweep * t ** 1.25
        outward = side * span * t
        r = width * math.sin(math.pi * t) ** .77
        height = z + rise * math.sin(math.pi * t) - span * (.31 + .28 * maturity) * t ** 2
        for edge in (-1, 0, 1):
            station = advance + r * edge
            fold = (.38 if edge == 0 else -.19) * r + .16 * maturity * edge * r
            points.append((x + dx * station - dy * outward,
                           y + dy * station + dx * outward, height + fold))
            warmth = maturity * t ** 2
            vein = .10 if edge == 0 else 0.
            colours.append(tuple(channel * (1 + vein) + warmth * shift
                                 for channel, shift in zip(colour, (.023, .009, -.009))))
    points.append((x + sweep * dx - side * span * dy,
                   y + sweep * dy + side * span * dx, z - span * (.31 + .28 * maturity)))
    colours.append(tuple(channel + maturity * shift for channel, shift in zip(colour, (.027, .011, -.01))))
    faces = [(0, 1, 2), (0, 2, 3)]
    for k in (1, 4, 7):
        faces.extend(((k, k + 3, k + 4, k + 1), (k + 1, k + 4, k + 5, k + 2)))
    faces.extend(((10, 13, 11), (11, 13, 12)))
    if side > 0:
        faces = [tuple(reversed(face)) for face in faces]
    return points, faces, colours


def coloured_mesh(asset, path, points, faces, material, colours, *, double_sided=False):
    mesh = UsdGeom.Mesh(asset.mesh(path, points, faces, material))
    mesh.CreateDoubleSidedAttr(double_sided)
    mesh.CreateDisplayColorPrimvar('vertex').Set(colours)
    vertices = [Gf.Vec3f(*point) for point in points]
    normals = [Gf.Vec3f(0.) for _ in points]
    for a, b, c, *rest in faces:
        normal = Gf.Cross(vertices[b] - vertices[a], vertices[c] - vertices[a])
        for index in (a, b, c, *rest):
            normals[index] += normal
    mesh.CreateNormalsAttr([normal.GetNormalized() for normal in normals])
    mesh.SetNormalsInterpolation('vertex')
    return mesh


def finish_coloured_mesh(asset, material, coat, roughness):
    path = f'/Asset/Materials/{material}'
    shader = UsdShade.Shader.Get(asset.stage, path + '/Surface')
    shade = UsdShade.Shader.Define(asset.stage, path + '/VertexColour')
    shade.CreateIdAttr('UsdPrimvarReader_float3')
    shade.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('displayColor')
    shader.GetInput('diffuseColor').ConnectToSource(shade.CreateOutput('result', Sdf.ValueTypeNames.Float3))
    shader.CreateInput('clearcoat', Sdf.ValueTypeNames.Float).Set(coat)
    shader.CreateInput('clearcoatRoughness', Sdf.ValueTypeNames.Float).Set(roughness)


def ring_faces(rings, sides):
    return [(a+k, a+(k+1)%sides, a+sides+(k+1)%sides, a+sides+k)
            for a in range(0, (rings-1)*sides, sides) for k in range(sides)]


def terracotta(asset, path, variant):
    # The rolled lip continues down into the inside wall, above the soil.
    profile = ((.037,.278), (.046,.290), (.069,.294), (.101,.294),
               (.131,.308), (.30,.365), (.432,.402), (.460,.413),
               (.472,.427), (.490,.435), (.509,.431), (.525,.417),
               (.529,.400), (.523,.385), (.505,.373), (.468,.372))
    sides = 36
    points, colours = [], []
    for z, radius in profile:
        for k in range(sides):
            angle = math.tau*k/sides
            warp = .004*math.sin(3*angle+variant)
            points.append(((radius+warp)*math.cos(angle), (radius+warp)*math.sin(angle), z))
            streak = (.5+.5*math.sin(13*angle+2*z+variant))**4
            patina = .88+.13*math.sin(5*angle+19*z+variant)-.12*streak
            salt = .12*(1.-z/.53)**2 + .17*math.exp(-((z-.490)/.034)**2)
            colours.append(tuple(c*patina+salt*s for c,s in zip((.47,.207,.117),(.24,.25,.22))))
    faces = ring_faces(len(profile), sides)
    coloured_mesh(asset, path, points, faces, 'planter_terracotta', colours)


def planter_trunk(asset, path, variant):
    rings, sides = 41, 14
    points, colours = [], []
    for j in range(rings):
        t = j/(rings-1)
        scar = .5+.5*math.cos(25*math.pi*t + .17*math.sin(5*t+variant))
        radius = .053+.034*(1-t) + .005*scar**5
        for k in range(sides):
            angle = math.tau*k/sides
            bark = radius*(1+.053*math.sin(5*angle+j*.45))
            x = .13*t**1.6+bark*math.cos(angle)
            y = .027*math.sin(math.pi*t)+bark*math.sin(angle)
            points.append((x,y,.499+1.28*t))
            weathered = .72+.28*scar + .11*math.sin(3*angle+j*.14)
            colours.append(tuple(v*weathered for v in (.24,.158,.085)))
    faces = ring_faces(rings, sides)
    coloured_mesh(asset, path, points, faces, 'planter_trunk', colours)


def planter_crown(asset, path, variant):
    rng = Random(811+variant)
    young, mature = 'planter_frond_new', 'planter_frond'
    batches = {name: ([], [], []) for name in (young, mature)}
    for j in range(18):
        angle = j*2.39996 + rng.uniform(-.12,.12) + variant*.61
        dx, dy = math.cos(angle), math.sin(angle)
        material = young if j%5==0 else mature
        points, faces, colours = batches[material]
        length = rng.uniform(.59,.91)
        arch = rng.uniform(.26,.40) + (.08 if material == young else 0.)
        droop = rng.uniform(.28,.50)
        bend = rng.uniform(-.12,.12)
        stations = 13
        for k in range(stations+1):
            t = k/stations
            r = length*t
            x = .13+dx*r-dy*bend*t*t
            y = dy*r+dx*bend*t*t
            z = 1.758+arch*math.sin(2.55*t)-droop*t*t
            start = len(points)
            radius = .012*(1-.85*t)
            points.extend(((x-dy*radius,y+dx*radius,z),(x+dy*radius,y-dx*radius,z)))
            colours.extend(((.12,.195,.043),(.12,.195,.043)))
            if k:
                faces.append((last,last+1,start+1,start))
            last = start
            if k == stations:
                continue
            base_span = .094+.127*math.sin(math.pi*t)**.65
            for side in (-1,1):
                span = base_span*rng.uniform(.82,1.12)
                sweep = .047+.115*t+rng.uniform(.008,.030)
                width = (.010+.014*math.sin(math.pi*t))*rng.uniform(.87,1.14)
                tint = rng.uniform(.70,.99)
                shade = tuple(tint*channel for channel in PALETTE[material][0])
                blade, surface, tones = palm_leaflet(
                    (x,y,z-.005), (dx,dy), side, span, sweep, width, shade,
                    .26+.47*t if material == mature else .24+.20*t, rise=.012,
                )
                offset = len(points)
                points.extend(blade)
                faces.extend(tuple(offset+i for i in face) for face in surface)
                colours.extend(tones)
    for name,(points,faces,colours) in batches.items():
        coloured_mesh(asset, f'{path}/{name}', points, faces, name, colours, double_sided=True)


def potted_palm(asset, path, variant):
    terracotta(asset, path+'/Clay', variant)
    planter_trunk(asset, path+'/Trunk', variant)
    soil = Details()
    soil.tube((0,0,.482),(0,0,.502),.373,'soil',sides=30)
    soil.write(asset, path)
    planter_crown(asset, path, variant)
