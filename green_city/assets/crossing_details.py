"""Waterfront curb ramps and the two-aspect pedestrian signal hardware."""

from math import cos, sin, tau

import numpy as np
from PIL import Image, ImageDraw
from pxr import Sdf, UsdGeom, UsdShade

from .geometry import PALETTE
from .green_city_77_details import Details


RAMP_HALF_LENGTH = 2.395
DRAIN_LENGTH = .68
ROAD_IVORY = ((.68, .65, .53), .76, 0.)
_WALK = (
    '.....##....',
    '.....##....',
    '.....#.....',
    '....###....',
    '...##.##...',
    '..##..###..',
    '......##...',
    '.....##....',
    '....####...',
    '...##..##..',
    '..##....##.',
    '.##......#.',
)
_STOP = (
    '....#.#....',
    '....#.#.#..',
    '..#.#.#.#..',
    '..#.#.#.#..',
    '..#.#.#.#..',
    '..#######..',
    '.########..',
    '.########..',
    '..######...',
    '...#####...',
    '....####...',
    '....####...',
)
_PAINT_TILES = 3
_PAINT_WIDTH = 96
_PAINT_HEIGHT = 768


def _paint_map(asset):
    folder = asset.path.parent / 'crossing_maps'
    folder.mkdir(exist_ok=True)
    rng = np.random.default_rng(3047)
    height, width = _PAINT_HEIGHT, _PAINT_WIDTH
    y, x = np.mgrid[:height, :width]
    tiles = []
    for _ in range(_PAINT_TILES):
        fine = rng.random((height, width))
        row = y / height
        edge = 1.6 + 1.5 * np.sin(45 * row + rng.uniform(0, tau))**2
        edge += .82 * np.sin(173 * row + rng.uniform(0, tau))
        inside = (np.minimum(x, width - 1 - x) > edge + 3 * fine) & (np.minimum(y, height - 1 - y) > 2 + fine)
        tracks = sum(np.exp(-((row - center) / .035)**2) for center in (.13, .35, .65, .87))
        pitting = fine > 1 - .024 * (1 + tracks)
        value = .96 + .065 * fine - .10 * tracks * (.5 + .5 * fine) + .029 * np.sin(66 * row + x * .045)
        paint = np.asarray(ROAD_IVORY[0]) * value[..., None]
        rgba = np.dstack((np.clip(paint, 0., 1.)**(1 / 2.2), inside & ~pitting))
        tile = Image.fromarray(np.rint(rgba * 255).astype('uint8'))
        draw = ImageDraw.Draw(tile)
        for center in (.13, .35, .65, .87):
            for _ in range(7):
                px = int(rng.integers(8, width - 8))
                py = round((center + rng.uniform(-.05, .05)) * height)
                sx, sy = rng.integers(1, 5, size=2)
                draw.polygon([(px - sx, py), (px, py - sy), (px + sx, py - 1),
                              (px + 1, py + sy)], fill=(0, 0, 0, 0))
        tiles.append(np.asarray(tile))
    filename = 'crossing_maps/paint.png'
    Image.fromarray(np.vstack(tiles)).save(asset.path.parent / filename)
    return filename


def crosswalk_paint(asset, crossings):
    PALETTE['road_crosswalk'] = ROAD_IVORY
    points, faces, texcoords = [], [], []
    for index, center in enumerate(crossings):
        for stripe in range(11):
            px = center + (stripe - 5) * .45
            corners = ((-.127, -2.36), (.127, -2.36), (.119, 2.36), (-.136, 2.36))
            first = len(points)
            points.extend((px + u, y, .003) for u, y in corners)
            faces.append((first, first + 1, first + 2, first + 3))
            # Inset UVs half a texel so the atlas does not bleed into the next stripe.
            tile = (stripe + index) % _PAINT_TILES
            half_pixel = .5 / _PAINT_HEIGHT
            lo = (tile + half_pixel) / _PAINT_TILES
            hi = (tile + 1 - half_pixel) / _PAINT_TILES
            if stripe % 2:
                lo, hi = hi, lo
            texcoords.extend(((0., lo), (1., lo), (1., hi), (0., hi)))
    prim = asset.mesh('/Asset/Markings/CrosswalkPaint', points, faces, 'road_crosswalk')
    types = Sdf.ValueTypeNames
    UsdGeom.PrimvarsAPI(prim).CreatePrimvar('st', types.TexCoord2fArray, 'vertex').Set(texcoords)
    material = '/Asset/Materials/road_crosswalk'
    surface = UsdShade.Shader.Get(asset.stage, material + '/Surface')
    reader = UsdShade.Shader.Define(asset.stage, material + '/UV')
    reader.CreateIdAttr('UsdPrimvarReader_float2')
    reader.CreateInput('varname', types.Token).Set('st')
    texture = UsdShade.Shader.Define(asset.stage, material + '/Paint')
    texture.CreateIdAttr('UsdUVTexture')
    texture.CreateInput('file', types.Asset).Set(Sdf.AssetPath('./' + _paint_map(asset)))
    texture.CreateInput('st', types.Float2).ConnectToSource(reader.CreateOutput('result', types.Float2))
    texture.CreateInput('sourceColorSpace', types.Token).Set('sRGB')
    for axis in ('wrapS', 'wrapT'):
        texture.CreateInput(axis, types.Token).Set('clamp')
    surface.GetInput('diffuseColor').ConnectToSource(texture.CreateOutput('rgb', types.Float3))
    surface.CreateInput('opacity', types.Float).ConnectToSource(texture.CreateOutput('a', types.Float))
    surface.CreateInput('opacityThreshold', types.Float).Set(.50)


def curb_and_ramps(asset, left, right, road_edge, crossings, drains):
    PALETTE.update({
        'curb_joint': ((.126, .132, .128), .86, 0.),
        'curb_stone': ((.43, .44, .40), .69, 0.),
        'curb_stone_pale': ((.49, .48, .43), .66, 0.),
        'tactile_ochre': ((.54, .324, .083), .78, 0.),
        'tactile_ochre_pale': ((.60, .381, .103), .77, 0.),
    })
    curb = Details()
    for side in (-1, 1):
        drain_half_length = DRAIN_LENGTH / 2 + .012
        openings = [(x - RAMP_HALF_LENGTH, x + RAMP_HALF_LENGTH) for x in crossings]
        openings += [(x - drain_half_length, x + drain_half_length) for x, y in drains if y * side > 0]
        cursor = left
        for end, resume in [*sorted(openings), (right, right)]:
            start, cursor = cursor, max(cursor, resume)
            if end - start <= .010:
                continue
            count = max(1, round((end - start) / .94))
            length = (end - start) / count
            y = side * (road_edge + .035)
            curb.box(((start + end) / 2, y, .0015), (end - start, .235, .003), 'curb_joint')
            for i in range(count):
                material = 'curb_stone_pale' if i % 3 == 1 else 'curb_stone'
                curb.box((start + (i + .5) * length, y, .005), (length - .010, .191, .009), material)
    curb.write(asset, '/Asset/Markings/CurbStones')

    for crossing, x in enumerate(crossings):
        ramp = Details()
        for side in (-1, 1):
            y = side * (road_edge + .25)
            ramp.box((x, y, .002), (2 * RAMP_HALF_LENGTH, .395, .004), 'curb_joint')
            tile_width = 2 * RAMP_HALF_LENGTH / 15
            for i in range(15):
                xx = x - RAMP_HALF_LENGTH + (i + .5) * tile_width
                material = 'tactile_ochre_pale' if i % 3 == 2 else 'tactile_ochre'
                ramp.box((xx, y, .005), (tile_width - .008, .372, .008), material)
                for column in (-1.5, -.5, .5, 1.5):
                    for row in (-2, -1, 0, 1, 2):
                        u, v = xx + column * .064, y + row * .066
                        ramp.tube((u, v, .009), (u, v, .016), .019, material, sides=8, end_radius=.012)
        ramp.write(asset, f'/Asset/Markings/Tactile_{crossing}')


def _diodes(asset, path, mask, center, face, material):
    x, y, z = center
    points, cells = [], []
    for row, line in enumerate(mask):
        for column, pixel in enumerate(line):
            if pixel == '#':
                index = len(points)
                u = x - face * (column - (len(line) - 1) / 2) * .015
                v = z + ((len(mask) - 1) / 2 - row) * .015
                points.extend((u - face * .0059 * cos(angle), y, v + .0059 * sin(angle))
                              for angle in (tau * i / 8 for i in range(8)))
                cells.append(tuple(range(index, index + 8)))
    return asset.mesh(path, points, cells, material)


def signal(asset, path, x, y):
    PALETTE.update({
        'signal_gasket': ((.018, .022, .021), .86, 0.),
        'signal_unlit': ((.024, .039, .041), .23, 0.),
        'signal_cast_metal': ((.088, .105, .107), .54, .39),
        'signal_button': ((.61, .45, .12), .42, .25),
    })
    asset.cylinder(path + '/PoleCollision', (x, y, 1.25), .095, 2.5)
    asset.cylinder(path + '/Pole', (x, y, 1.26), .048, 2.52, 'signal_cast_metal')
    asset.cylinder(path + '/Collar', (x, y, .12), .102, .24, 'brass')
    asset.box(path + '/Housing', (x, y, 2.265), (.386, .236, .502), 'signal_cast_metal')
    asset.box(path + '/Bracket', (x, y, 1.976), (.178, .175, .09), 'graphite')
    asset.box(path + '/ButtonBody', (x, y, 1.085), (.13, .162, .214), 'signal_button')

    trim = Details()
    for index, face in enumerate((-1, 1)):
        trim.box((x, y + face * .130, 2.266), (.342, .031, .464), 'signal_gasket')
        trim.box((x, y + face * .222, 2.517), (.356, .214, .027), 'graphite')
        for side in (-1, 1):
            trim.box((x + side * .176, y + face * .182, 2.421), (.021, .134, .178), 'graphite')
            trim.tube((x + side * .144, y + face * .146, 2.462),
                      (x + side * .144, y + face * .158, 2.462), .0065, 'steel', sides=6)
        trim.tube((x, y + face * .081, 1.072), (x, y + face * .098, 1.072), .035, 'signal_gasket')
        trim.tube((x, y + face * .098, 1.072), (x, y + face * .109, 1.072), .020, 'steel')
        for color, mask, z, material in (('Red', _STOP, 2.375, 'stop_light'),
                                          ('Green', _WALK, 2.153, 'walk_light')):
            trim.box((x, y + face * .147, z), (.269, .014, .203), 'signal_unlit')
            lens = _diodes(asset, f'{path}/{color}/Lens_{index}', mask,
                           (x, y + face * .156, z), face, material)
            if color == 'Green':
                UsdGeom.Imageable(lens).MakeInvisible()
    trim.write(asset, path + '/Fittings')
