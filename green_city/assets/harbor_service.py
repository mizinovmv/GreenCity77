"""Passenger ferry and surface wake for the channel behind the Port Lazurny quay."""

from math import atan2, cos, degrees, sin, tau

import numpy as np
from pxr import Gf, Sdf, UsdGeom, UsdLux, UsdShade

from .coastal_motion import MOTION_SECONDS
from .finishes import connect_texture, fields, save_map
from .geometry import Asset, PALETTE
from .green_city_77_details import Details
from .green_city_77_frontage import lettered_panel, slab
from .sea import swell


# Local coordinates put the bow on +X and the port side on +Y.
STATIONS = (
    (-8.25, 1.61, -.46, .88), (-8.02, 1.87, -.62, .89), (-7.44, 2.01, -.74, .93),
    (-6.2, 2.09, -.83, .98), (-4.2, 2.12, -.86, 1.01), (-1.6, 2.12, -.87, 1.02),
    (1.2, 2.11, -.86, 1.04), (3.5, 2.04, -.79, 1.08), (5.15, 1.80, -.67, 1.14),
    (6.5, 1.41, -.53, 1.24), (7.55, .91, -.37, 1.37), (8.18, .45, -.22, 1.51),
    (8.47, .12, -.10, 1.62), (8.52, .02, .05, 1.66),
)
HULL_MATERIALS = (
    'ferry_antifouling', 'ferry_hull', 'ferry_waterline', 'ferry_hull', 'ferry_rubrail',
)
WAKE_ROWS = 25
WAKE_SIDES = (-1, 0, 1)
SURFACES = {
    'ferry_antifouling': ((.27, .055, .032), .61, .08),
    'ferry_hull': ((.028, .153, .176), .30, .13),
    'ferry_waterline': ((.66, .46, .19), .42, .12),
    'ferry_rubrail': ((.038, .050, .055), .48, .18),
    'ferry_deck': ((.155, .184, .181), .66, .08),
    'ferry_ivory': ((.78, .74, .61), .36, .09),
    'ferry_roof': ((.146, .238, .229), .39, .15),
    'ferry_glass': ((.54, .66, .69), .095, .02),
    'ferry_seats': ((.084, .19, .203), .71, 0.),
    'ferry_trim': ((.118, .143, .150), .32, .63),
    'ferry_lifebuoy': ((.79, .136, .048), .46, .02),
    'ferry_cabin_light': ((.96, .65, .34), .38, 0.),
    'ferry_white_light': ((.89, .94, 1.), .29, 0.),
    'ferry_port_light': ((.98, .065, .031), .25, 0.),
    'ferry_starboard_light': ((.04, .86, .31), .25, 0.),
    'ferry_foam': ((.55, .67, .65), .86, 0.),
}


def position(seconds):
    phase = tau * seconds / 48.
    x = -65. + 1.52 * seconds
    y = 27.25 + .79 * sin(phase)
    course = atan2(.79 * tau / 48. * cos(phase), 1.52)
    return x, y, course


def ship_motion(asset, root):
    node = UsdGeom.Xform.Define(asset.stage, root)
    translate = node.AddTranslateOp()
    rotation = node.AddRotateXYZOp()
    rate = asset.stage.GetTimeCodesPerSecond()
    for frame in range(MOTION_SECONDS * 5 + 1):
        t = frame / 5.
        x, y, yaw = position(t)
        heave = swell(x, y) * .49 - .096 + .028 * sin(tau * t / 3.2)
        at = t * rate
        translation = Gf.Vec3d(x, y, heave)
        heading = Gf.Vec3f(.72 * sin(tau * t / 4.7), .39 * sin(tau * t / 3.8), degrees(yaw))
        if frame == 0:
            translate.Set(translation)
            rotation.Set(heading)
        translate.Set(translation, at)
        rotation.Set(heading, at)


def hull(asset, root):
    # Each station ends at the deck edge. Matching normals continue across the paint bands.
    for side, name in ((-1, 'Starboard'), (1, 'Port')):
        rings = []
        for x, width, keel, deck in STATIONS:
            water = max(.08, keel + .06)
            rings.append(tuple(Gf.Vec3f(x, side * width * fraction, z) for fraction, z in (
                (.45, keel), (.81, .42 * keel + .58 * water), (.959, water), (.975, water + .105),
                (.983, deck - .075), (1., deck),
            )))
        normals = []
        for index, ring in enumerate(rings):
            prior, following = rings[max(0, index - 1)], rings[min(len(rings) - 1, index + 1)]
            normals.append(tuple((side * Gf.Cross(ring[min(band + 1, 5)] - ring[max(band - 1, 0)],
                                                 following[band] - prior[band])).GetNormalized()
                                 for band in range(len(ring))))
        faces = [(2*i, 2*i+1, 2*i+3, 2*i+2) for i in range(len(rings) - 1)]
        if side < 0:
            faces = [tuple(reversed(face)) for face in faces]
        for band, coating in enumerate(HULL_MATERIALS):
            points = [vertex for ring in rings for vertex in ring[band:band+2]]
            mesh = UsdGeom.Mesh(asset.mesh(f'{root}/Hull/{name}_{band}', points, faces, coating))
            mesh.CreateNormalsAttr([normal for ring in normals for normal in ring[band:band+2]])
            mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
            if coating == 'ferry_hull':
                length = STATIONS[-1][0] - STATIONS[0][0]
                uv = [((x-STATIONS[0][0])/length, .21 + .47*z)
                      for x, _, z in points]
                UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
                    'st', Sdf.ValueTypeNames.TexCoord2fArray, 'vertex').Set(uv)
    deck = [(x, side * width, z) for x, width, _, z in STATIONS for side in (-1, 1)]
    faces = [(2*i, 2*i+2, 2*i+3, 2*i+1) for i in range(len(STATIONS) - 1)]
    asset.mesh(root + '/Hull/Deck', deck, faces, 'ferry_deck')
    for end, tag in ((0, 'Transom'), (-1, 'Stem')):
        x, width, keel, z = STATIONS[end]
        points = [(x, -width*.45, keel), (x, -width, z), (x, width, z), (x, width*.45, keel)]
        order = (0, 1, 2, 3) if end == 0 else (3, 2, 1, 0)
        cap = asset.mesh(root + '/Hull/' + tag, points, [order], 'ferry_hull')
        UsdGeom.PrimvarsAPI(cap).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, 'vertex').Set(
            [(.5 + y/(2.*width), .21 + .47*height) for _, y, height in points])


def hull_finish(asset):
    folder = asset.path.parent / 'maps'
    folder.mkdir(exist_ok=True)
    grain, clouds, x, y = fields(438, 512)
    salt = (.5 + .5*np.cos(36*x + .41*clouds))**10 * np.exp(-y*.74)
    scuffs = np.clip((grain + .18*clouds - .84)*1.81, 0., 1.)
    brightness = .73 + .065*clouds + .10*grain - .16*salt + .063*scuffs
    save_map(folder/'ferry_hull_color.png', np.repeat(brightness[:, :, None], 3, axis=2))
    save_map(folder/'ferry_hull_roughness.png', .25 + .09*grain + .12*salt + .075*scuffs)
    path = '/Asset/Materials/ferry_hull'
    shader = UsdShade.Shader.Get(asset.stage, path + '/Surface')
    reader = UsdShade.Shader.Define(asset.stage, path + '/UV')
    reader.CreateIdAttr('UsdPrimvarReader_float2')
    reader.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('st')
    uv = reader.CreateOutput('result', Sdf.ValueTypeNames.Float2)
    for channel, target in (('color', 'diffuseColor'), ('roughness', 'roughness')):
        connect_texture(asset.stage, shader, uv, 'ferry_hull', channel, target, (1., 1.))
        texture = UsdShade.Shader.Get(asset.stage, f'{path}/Map_{channel}')
        for axis in ('wrapS', 'wrapT'):
            texture.GetInput(axis).Set('clamp')
    pigment = UsdShade.Shader.Get(asset.stage, path + '/Map_color')
    pigment.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set((.069, .279, .320, 1.))
    shader.CreateInput('clearcoat', Sdf.ValueTypeNames.Float).Set(.24)
    shader.CreateInput('clearcoatRoughness', Sdf.ValueTypeNames.Float).Set(.36)


def passenger_cabin(asset, root, trim):
    cabin = root + '/Cabin'
    slab(asset, cabin + '/Sill', (-.45, 0., 1.30), (10.85, 3.18, .47), .21, 'ferry_ivory')
    slab(asset, cabin + '/Roof', (-.43, 0., 2.75), (11.25, 3.42, .175), .35, 'ferry_roof')
    slab(asset, cabin + '/RoofEdge', (-.43, 0., 2.66), (11.22, 3.41, .073), .34, 'ferry_ivory')
    jambs = (-5.79, -4.37, -2.86, -1.35, .16, 1.67, 3.18, 4.92)
    for side, name in ((-1, 'Starboard'), (1, 'Port')):
        y = side * 1.575
        for index, (start, end) in enumerate(zip(jambs, jambs[1:])):
            points = [(start+.04, y, 1.55), (end-.04, y, 1.55),
                      (end-.04, y, 2.575), (start+.04, y, 2.575)]
            order = (0, 1, 2, 3) if side < 0 else (3, 2, 1, 0)
            mesh = UsdGeom.Mesh(asset.mesh(f'{cabin}/{name}Window_{index}', points, [order], 'ferry_glass'))
            mesh.CreateDoubleSidedAttr(True)
        for x in jambs:
            trim.tube((x, y, 1.50), (x, y, 2.64), .044, 'ferry_trim')
        for z in (1.53, 2.59):
            trim.tube((jambs[0], y, z), (jambs[-1], y, z), .034, 'ferry_trim')
        y_inner = side * .95
        for row in range(5):
            x = -4.35 + row * 1.52
            trim.box((x, y_inner, 1.34), (.62, .68, .14), 'ferry_seats')
            trim.box((x-.27, y_inner, 1.64), (.12, .67, .56), 'ferry_seats')
            trim.tube((x, y_inner-.22, 1.08), (x, y_inner-.22, 1.29), .041, 'ferry_trim')
        lettered_panel(asset, f'{cabin}/Service_{name}', 'HARBOR LOOP', (-.9, side*1.598, 1.33),
                       (2.09, .275), subtitle='PORT LAZURNY FERRY SERVICE', reverse=side < 0)
    for x, tag in ((-5.79, 'Aft'), (4.92, 'Forward')):
        for side in (-1, 1):
            points = [(x, side*.54, 1.51), (x, side*1.57, 1.51),
                      (x, side*1.57, 2.63), (x, side*.54, 2.63)]
            mesh = UsdGeom.Mesh(asset.mesh(f'{cabin}/{tag}Glass_{side+1}', points, [(0,1,2,3)], 'ferry_glass'))
            mesh.CreateDoubleSidedAttr(True)
            trim.tube((x, side*.53, 1.19), (x, side*.53, 2.65), .054, 'ferry_trim')
    # Flat lamp housings sit under the roof so the pane reflections reveal the interior.
    for index, x in enumerate((-3.9, -.9, 2.2)):
        trim.box((x, 0., 2.61), (1.43, .16, .054), 'ferry_cabin_light')
        light = UsdLux.SphereLight.Define(asset.stage, f'{cabin}/CabinLamp_{index}')
        light.AddTranslateOp().Set((x, 0., 2.44))
        light.CreateRadiusAttr(.20)
        light.CreateColorAttr((1., .67, .40))
        light.CreateIntensityAttr(690.)
        light.CreateSpecularAttr(.18)


def pilothouse(asset, root, trim):
    bridge = root + '/Bridge'
    slab(asset, bridge + '/Base', (2.96, 0., 2.91), (3.29, 2.45, .29), .15, 'ferry_ivory')
    slab(asset, bridge + '/Roof', (2.87, 0., 3.73), (3.39, 2.54, .135), .22, 'ferry_ivory')
    outline = ((1.35, -1.16), (4.58, -1.16), (4.74, -.69), (4.74, .69),
               (4.58, 1.16), (1.35, 1.16))
    ledge = [(x, y, 3.02) for x, y in outline]
    canopy = [(x - max(0., x-3.7)*.34, y*.99, 3.66) for x, y in outline]
    points = ledge + canopy
    panes = [(i, (i+1)%6, (i+1)%6+6, i+6) for i in range(6)]
    mesh = UsdGeom.Mesh(asset.mesh(bridge + '/Windshield', points, panes, 'ferry_glass'))
    mesh.CreateDoubleSidedAttr(True)
    for start, end in zip(ledge, canopy):
        trim.tube(start, end, .044, 'ferry_trim')
    trim.box((3.88, 0., 3.18), (.48, 1.57, .24), 'ferry_roof')
    trim.box((2.21, 0., 3.16), (.59, .60, .19), 'ferry_seats')
    trim.tube((2.86, 0., 3.76), (2.78, 0., 4.60), .045, 'ferry_trim', end_radius=.026)
    trim.tube((2.78, -.43, 4.27), (2.78, .43, 4.27), .025, 'ferry_trim')
    trim.tube((2.78, 0., 4.52), (2.78, 0., 4.71), .075, 'ferry_white_light')
    trim.tube((-8.02, 0., 1.34), (-8.02, 0., 1.47), .081, 'ferry_white_light')
    for side, lens in ((-1, 'ferry_starboard_light'), (1, 'ferry_port_light')):
        trim.box((4.15, side*1.25, 3.24), (.15, .19, .20), 'ferry_trim')
        trim.box((4.23, side*1.31, 3.24), (.09, .094, .11), lens)


def deck_fittings(asset, root, trim):
    for side in (-1, 1):
        for end in (STATIONS[1:4], STATIONS[8:]):
            posts = [(x, side*(width-.07), deck) for x, width, _, deck in end]
            for x, y, z in posts:
                trim.tube((x, y, z), (x, y, z+.77), .022, 'ferry_trim')
            for (x, y, z), (u, v, w) in zip(posts, posts[1:]):
                for height in (.36, .77):
                    trim.tube((x, y, z+height), (u, v, w+height), .019, 'ferry_trim')
        # Boarding fenders, aft bollards and a life ring on the cabin bulkhead.
        for x in (-6.5, -3.7, -.32, 3.8):
            trim.oval((x, side*2.08, .59), (.21, .135, .34), 'rubber')
            trim.tube((x, side*2.04, 1.03), (x, side*2.12, .84), .023, 'ferry_trim')
        trim.tube((-7.27, side*1.17, .93), (-7.27, side*1.17, 1.21), .097, 'ferry_trim')
        trim.tube((-7.50, side*1.17, 1.18), (-7.04, side*1.17, 1.18), .052, 'ferry_trim')
        cx, cy, cz = -5.94, side*1.17, 1.96
        for i in range(24):
            a, b = tau*i/24., tau*(i+1)/24.
            trim.tube((cx, cy+.273*cos(a), cz+.273*sin(a)), (cx, cy+.273*cos(b), cz+.273*sin(b)),
                      .051, 'ferry_ivory' if i%6 == 0 else 'ferry_lifebuoy')
    trim.write(asset, root + '/Fittings')


def wake_vertices(t):
    """World-space foam ages downstream as the ferry pulls away from its stern."""
    vertices = []
    for side in WAKE_SIDES:
        for index in range(WAKE_ROWS):
            age = .14 + index * (.29 if side == 0 else .45)
            x, y, yaw = position(t - age)
            across = side * (.99 + .39*age + .012*age*age)
            across += .19 * sin(age*2.4 + side*.97)
            width = (.32 + .026*age) if side == 0 else (.14 + .020*age)
            width *= .68 + .32 * sin(2.7*age + .48*t + side)**2
            for edge in (-width, 0., width):
                xx = x - 8.20*cos(yaw) - (across+edge)*sin(yaw)
                yy = y - 8.20*sin(yaw) + (across+edge)*cos(yaw)
                vertices.append((xx, yy, swell(xx, yy) + .026))
    return vertices


def wake(asset):
    faces = []
    for stripe in range(len(WAKE_SIDES)):
        for row in range(WAKE_ROWS - 1):
            k = 3 * (stripe * WAKE_ROWS + row)
            faces.extend(((k, k+1, k+4, k+3), (k+1, k+2, k+5, k+4)))
    mesh = UsdGeom.Mesh(asset.mesh('/Asset/Wake', wake_vertices(0.), faces, 'ferry_foam'))
    mesh.CreateDoubleSidedAttr(True)
    strength = []
    for side in WAKE_SIDES:
        for i in range(WAKE_ROWS):
            lifetime = (1. - i/(WAKE_ROWS-1))**1.3
            cloud = .28 + .72 * sin(.56*i + 1.45*side)**4
            strength.extend((0., (.29 if side else .38) * lifetime * cloud, 0.))
    UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('foamOpacity', Sdf.ValueTypeNames.FloatArray, 'vertex').Set(strength)
    material = '/Asset/Materials/ferry_foam'
    shader = UsdShade.Shader.Get(asset.stage, material + '/Surface')
    shader.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).Set((.06, .094, .091))
    shader.CreateInput('ior', Sdf.ValueTypeNames.Float).Set(1.33)
    reader = UsdShade.Shader.Define(asset.stage, material + '/Opacity')
    reader.CreateIdAttr('UsdPrimvarReader_float')
    reader.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('foamOpacity')
    shader.CreateInput('opacity', Sdf.ValueTypeNames.Float).ConnectToSource(
        reader.CreateOutput('result', Sdf.ValueTypeNames.Float))
    rate = asset.stage.GetTimeCodesPerSecond()
    for frame in range(MOTION_SECONDS * 5 + 1):
        at = frame * rate / 5.
        points = wake_vertices(frame / 5.)
        mesh.GetPointsAttr().Set(points, at)
        mesh.GetExtentAttr().Set(UsdGeom.PointBased.ComputeExtent(mesh.GetPointsAttr().Get(at)), at)


def write_harbor_service(path):
    asset = Asset(path, (17., 4.3, 5.6), 'weathered steel and painted aluminum', 0.)
    asset.path.parent.mkdir(parents=True, exist_ok=True)
    asset.stage.SetTimeCodesPerSecond(24.)
    asset.stage.SetStartTimeCode(0.)
    asset.stage.SetEndTimeCode(24. * MOTION_SECONDS)
    PALETTE.update(SURFACES)
    root = '/Asset/Ferry'
    ship_motion(asset, root)
    hull(asset, root)
    hull_finish(asset)
    trim = Details()
    passenger_cabin(asset, root, trim)
    pilothouse(asset, root, trim)
    deck_fittings(asset, root, trim)
    glass = UsdShade.Shader.Get(asset.stage, '/Asset/Materials/ferry_glass/Surface')
    glass.CreateInput('opacity', Sdf.ValueTypeNames.Float).Set(.135)
    glass.CreateInput('ior', Sdf.ValueTypeNames.Float).Set(1.47)
    wake(asset)
    return asset.save()


def harbor_service(asset):
    path = write_harbor_service(asset.path.with_name('harbor-service.usdc'))
    asset.xform('/Asset/HarborService').GetReferences().AddReference(f'./{path.name}')
