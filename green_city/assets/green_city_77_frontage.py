"""Original storefront graphics, market interiors and stepped harbour facades."""
from math import cos, pi, sin, tau

import numpy as np
from PIL import Image, ImageDraw
from pxr import Sdf, UsdGeom, UsdShade

from .green_city_77_details import Details
from .finishes import connect_texture, fields, save_map
from .geometry import PALETTE
from .sign_lettering import draw_centered, fit


SIGN_STYLES = {
    'enamel': ((16, 36, 45), (255, 238, 201), (104, 216, 198), .42),
    'ceramic': ((229, 209, 160), (22, 48, 57), (42, 111, 110), .03),
    'painted': ((83, 43, 28), (255, 221, 151), (222, 158, 84), .16),
    'neon': ((29, 12, 32), (255, 168, 202), (249, 95, 138), 1.18),
}
SHOP_SIGNS = {
    'NACRE': ('Токаревский улов', 'РЫБА И МОРЕПРОДУКТЫ', 'ceramic', 'teal_cloth'),
    'MARCHE': ('Тихоокеанский ряд', 'ПРИМОРСКИЙ РЫНОК', 'enamel', 'saffron_cloth'),
    'green_city_77_': ('Бухта у маяка', 'ГОСТИНИЦА', 'ceramic', 'rust_cloth'),
    'SOLANA': ('Соль и туман', 'БАР У ПРИЧАЛА', 'neon', 'wine_cloth'),
    'VERRE': ('Стекляшка', 'КЕРАМИКА И КОФЕ', 'painted', 'olive_cloth'),
    'CANTINE': ('Камбуз № 7', 'ПОРТОВАЯ СТОЛОВАЯ', 'ceramic', 'teal_cloth'),
    'POSTE': ('Почта у сопки', 'ПОСЫЛКИ И ОТКРЫТКИ', 'enamel', 'navy_cloth'),
    'AURORA': ('Тёплый рейд', 'КОФЕ И МОРОЖЕНОЕ', 'neon', 'rust_cloth'),
}


def rounded_outline(width, depth, radius):
    for i, (x, y) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for j in range(6):
            angle = (i+j/5)*pi/2
            yield (x*(width/2-radius)+radius*cos(angle), y*(depth/2-radius)+radius*sin(angle))


def slab(asset, path, center, size, radius, material, *, textured=False):
    x, y, z = center
    w, d, h = size
    outline = list(rounded_outline(w, d, radius))
    n = len(outline)
    points = [(x+u, y+v, z+level*h/2) for level in (-1, 1) for u, v in outline]
    sides = [(i, (i+1)%n, (i+1)%n+n, i+n) for i in range(n)]
    mesh = asset.mesh(path, points, [*sides, tuple(range(n, 2*n)), tuple(reversed(range(n)))], material)
    if textured:
        st = []
        distance = 0.
        for i in range(n):
            j = (i+1)%n
            u, v = outline[i]
            du, dv = outline[j][0]-u, outline[j][1]-v
            end = distance + (du*du+dv*dv)**.5/3.7
            st.extend(((distance, 0.), (end, 0.), (end, h/2.9), (distance, h/2.9)))
            distance = end
        st.extend((u/3.7, v/2.9) for u, v in (*outline, *reversed(outline)))
        UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, 'faceVarying').Set(st)
    return mesh


def stucco_maps(asset, walls):
    root = asset.path.parent/'maps'
    grain, cloud, _, _ = fields(638)
    _, stains, _, _ = fields(1009)
    relief = .022*grain + .053*cloud + .023*stains
    dx = np.roll(relief, 1, axis=1)-np.roll(relief, -1, axis=1)
    dy = np.roll(relief, 1, axis=0)-np.roll(relief, -1, axis=0)
    normals = np.stack((dx, dy, np.ones_like(relief)), axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    tone = np.clip(.91 + .045*cloud + .032*(grain-.5) - .064*np.maximum(stains, 0.), .69, .99)
    save_map(root/'green_city_77_stucco_color.png', np.repeat(tone[:, :, None], 3, axis=2))
    save_map(root/'green_city_77_stucco_roughness.png', .76 + .08*grain + .039*cloud)
    save_map(root/'green_city_77_stucco_normal.png', .5 + .5*normals)
    for wall in walls:
        shader = UsdShade.Shader.Get(asset.stage, f'/Asset/Materials/{wall}/Surface')
        reader = UsdShade.Shader.Define(asset.stage, shader.GetPath().GetParentPath().AppendChild('UV'))
        reader.CreateIdAttr('UsdPrimvarReader_float2')
        reader.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('st')
        uv = reader.CreateOutput('result', Sdf.ValueTypeNames.Float2)
        shader.CreateInput('normal', Sdf.ValueTypeNames.Normal3f)
        for channel, target in (('color', 'diffuseColor'), ('roughness', 'roughness'), ('normal', 'normal')):
            connect_texture(asset.stage, shader, uv, 'green_city_77_stucco', channel, target, (1., 1.))
        texture = UsdShade.Shader.Get(asset.stage, shader.GetPath().GetParentPath().AppendChild('Map_color'))
        texture.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set((*PALETTE[wall][0], 1.))


def graphic_panel(asset, path, image, center, size, *, emission, reverse=False):
    x, y, z = center
    w, h = size
    key = 'art_' + path.rsplit('/', 1)[-1].lower()
    folder = asset.path.parent/'green_city_77_maps'
    folder.mkdir(exist_ok=True)
    image.save(folder/(key+'.png'))
    PALETTE[key] = ((.025, .039, .048), .48, .05)
    points = [(x+w/2, y, z-h/2), (x-w/2, y, z-h/2), (x-w/2, y, z+h/2), (x+w/2, y, z+h/2)]
    face = (3, 2, 1, 0) if reverse else (0, 1, 2, 3)
    sign = asset.mesh(path, points, [face], key)
    uv = [(1, 0), (0, 0), (0, 1), (1, 1)] if reverse else [(0, 0), (1, 0), (1, 1), (0, 1)]
    values = Sdf.ValueTypeNames
    UsdGeom.PrimvarsAPI(sign).CreatePrimvar('st', values.TexCoord2fArray, 'vertex').Set(uv)
    material_path = f'/Asset/Materials/{key}'
    shader = UsdShade.Shader.Get(asset.stage, material_path+'/Surface')
    reader = UsdShade.Shader.Define(asset.stage, material_path+'/UV')
    reader.CreateIdAttr('UsdPrimvarReader_float2')
    reader.CreateInput('varname', values.Token).Set('st')
    for label, channel, gain in (('Ink', 'diffuseColor', 1.), ('Glow', 'emissiveColor', emission)):
        if not gain:
            continue
        texture = UsdShade.Shader.Define(asset.stage, f'{material_path}/{label}')
        texture.CreateIdAttr('UsdUVTexture')
        texture.CreateInput('file', values.Asset).Set(Sdf.AssetPath(f'./green_city_77_maps/{key}.png'))
        texture.CreateInput('st', values.Float2).ConnectToSource(reader.CreateOutput('result', values.Float2))
        texture.CreateInput('sourceColorSpace', values.Token).Set('sRGB')
        for axis in ('wrapS', 'wrapT'):
            texture.CreateInput(axis, values.Token).Set('clamp')
        texture.CreateInput('scale', values.Float4).Set((gain, gain, gain, 1.))
        shader.CreateInput(channel, values.Color3f).ConnectToSource(texture.CreateOutput('rgb', values.Float3))


def lettered_panel(asset, path, text, center, size, *, style='enamel', subtitle=None, reverse=False):
    background, ink, accent, emission = SIGN_STYLES[style]
    image = Image.new('RGB', (1024, 256), background)
    draw = ImageDraw.Draw(image)
    if style == 'ceramic':
        for x in range(19, 1024, 70):
            draw.line((x, 0, x, 256), fill=(209, 191, 150), width=2)
        draw.line((0, 128, 1024, 128), fill=(209, 191, 150), width=2)
        draw.rectangle((20, 16, 1004, 239), outline=accent, width=9)
        for x in (63, 961):
            draw.polygon(((x, 81), (x+30, 125), (x, 169), (x-30, 125)), outline=accent, width=4)
            draw.ellipse((x-13, 112, x+13, 138), fill=accent)
    else:
        draw.rounded_rectangle((16, 16, 1007, 239), 25, outline=accent, width=5)
        for x in (52, 972):
            draw.ellipse((x-9, 115, x+9, 133), fill=accent)
    font = fit(text, 816, 114 if subtitle else 148, 146, serif=style in ('ceramic', 'painted'))
    draw_centered(draw, (512, 99 if subtitle else 128), text, font=font, fill=ink,
                  stroke_width=1 if style in ('ceramic', 'neon') else 0)
    if subtitle:
        draw_centered(draw, (512, 185), subtitle, font=fit(subtitle, 790, 37, 40), fill=accent)
    graphic_panel(asset, path, image, center, size, emission=emission, reverse=reverse)


def poster(asset, name, center, title, subtitle, *, sport=False):
    image = Image.new('RGB', (384, 576), (235, 209, 160))
    draw = ImageDraw.Draw(image)
    teal, terracotta, navy = (37, 105, 110), (184, 76, 48), (26, 48, 65)
    draw.rectangle((13, 13, 371, 563), outline=navy, width=5)
    draw.rectangle((28, 122, 356, 421), fill=teal)
    if sport:
        for x, y, radius in ((127, 239, 54), (231, 306, 69), (277, 210, 34)):
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=(245, 228, 182), outline=navy, width=6)
            draw.regular_polygon((x, y, radius*.45), 5, rotation=24, fill=navy)
    else:
        draw.ellipse((199, 149, 311, 261), fill=(242, 183, 87))
        draw.polygon(((42, 322), (181, 172), (181, 322)), fill=(246, 225, 180))
        draw.polygon(((196, 221), (266, 321), (196, 321)), fill=terracotta)
        draw.polygon(((43, 340), (336, 340), (264, 386), (93, 386)), fill=navy)
        for y in (392, 405):
            draw.line((38, y, 342, y), fill=(189, 217, 186), width=3)
    draw_centered(draw, (192, 71), title, font=fit(title, 322, 69, 57, serif=True), fill=navy)
    draw_centered(draw, (192, 482), subtitle, font=fit(subtitle, 322, 39, 34), fill=terracotta)
    draw.line((52, 532, 332, 532), fill=navy, width=3)
    graphic_panel(asset, name, image, center, (.58, .87), emission=.02)


def awning(asset, path, x, width, facade, z, main):
    detail = Details()
    segments = round(width/.43)
    reach = 1.28
    for i in range(segments):
        left, right = x+width*(i/segments-.5), x+width*((i+1)/segments-.5)
        striped = main not in ('navy_cloth', 'wine_cloth')
        hue = 'sailcloth' if striped and i % 4 in (1, 2) else main
        points = [(xx, facade+d, z-h) for d, h in ((0, 0), (.52, .08), (.95, .25), (reach, .47))
                  for xx in (left, right)]
        detail.mesh(points, [(0, 1, 3, 2), (2, 3, 5, 4), (4, 5, 7, 6)], hue)
        mid = (left+right)/2
        detail.mesh([(left, facade+reach, z-.47), (right, facade+reach, z-.47),
                     (right, facade+reach, z-.57), (mid, facade+reach, z-.62), (left, facade+reach, z-.57)],
                    [(0, 1, 2, 3, 4)], hue)
    for xx in (x-width/2+.09, x+width/2-.09):
        detail.tube((xx, facade, z-.66), (xx, facade+reach, z-.48), .023, 'bronze_frame')
    detail.tube((x-width/2, facade+reach, z-.46), (x+width/2, facade+reach, z-.46), .019, 'bronze_frame')
    detail.write(asset, path, double_sided=(main, 'sailcloth'))


def storefront(asset, path, x, width, y, name, index):
    title, subtitle, sign_style, cloth = SHOP_SIGNS[name]
    frame = ('marine_frame', 'bronze_frame', 'marine_frame', 'wine_frame')[index%4]
    detail = Details()
    detail.box((x, y-.62, 1.67), (width-.18, .14, 2.68), 'shop_wood')
    detail.box((x, y-.12, .52), (width-.26, .40, .40), frame)
    for side in (-1, 1):
        xx = x+side*width*.48
        detail.box((xx, y+.046, 1.70), (.21, .44, 2.77), 'shell_stone')
        detail.box((xx, y+.065, .46), (.27, .48, .25), 'bronze_frame')
        detail.box((xx, y+.066, 2.91), (.31, .49, .14), 'shell_stone')
        xx = x+side*width*.28
        display = width*.34
        detail.box((xx, y-.24, .81), (display, .56, .65), 'shop_wood')
        for z in (1.13, 1.63, 2.09):
            detail.box((xx, y-.27, z), (display, .42, .043), 'shell_stone')
            for j in range(6):
                radius = .056+.015*((j+index)%3)
                item_z = z + .09+.018*(j%3)
                detail.tube((xx+(j-2.5)*display/7, y-.19, z+.022),
                            (xx+(j-2.5)*display/7, y-.19, item_z+.075), radius,
                            ('pottery_blue', 'amber_glass', 'shell_stone', 'market_olive')[(j+index)%4],
                            end_radius=radius*.74)
        detail.box((xx, y-.39, 2.33), (display-.12, .08, .07), 'shop_light')
        detail.box((xx, y+.074, 2.51), (display+.07, .08, .09), frame)
        detail.box((xx, y+.065, 1.98), (display+.07, .08, .053), frame)
        detail.box((xx, y+.055, 2.25), (display+.03, .036, .46), 'transom_glass')
    for xx in (x-width*.12, x+width*.12):
        detail.box((xx, y+.089, 1.60), (.08, .16, 2.50), frame)
        detail.box((xx+(.10 if xx<x else -.10), y+.133, 1.15), (.043, .05, .23), 'brass')
    detail.box((x, y-.078, 1.75), (width*.22, .07, 1.77), 'interior_curtain')
    detail.box((x, y+.15, 2.96), (width-.35, .34, .10), frame)
    detail.box((x, y+.34, 3.54), (width*.85, .23, .78), frame)
    detail.write(asset, path+'/Joinery')
    awning(asset, path+'/Awning', x, width*.91, y+.10, 3.00, cloth)
    lettered_panel(asset, path+'/Marquee_'+name, title, (x, y+.464, 3.54), (width*.81, .68),
                   subtitle=subtitle, style=sign_style)


def upper_window(detail, x, y, z, index, mode):
    stone = 'shell_stone'
    detail.box((x, y+.038, z), (1.06, .13, 1.76), 'bronze_frame')
    glass = 'warm_window_light' if index%5 in (1, 2) else 'upper_glass'
    detail.box((x, y+.108, z), (.82, .038, 1.48), glass)
    detail.box((x, y+.144, z+.32), (.91, .072, .048), 'marine_frame')
    detail.box((x, y+.144, z), (.046, .062, 1.52), 'marine_frame')
    detail.box((x, y+.21, z-.80), (1.24, .43, .113), stone)
    detail.box((x, y+.14, z+.86), (1.21, .26, .103), stone)
    if glass == 'warm_window_light':
        for side in (-1, 1):
            detail.box((x+.30*side, y+.137, z-.08), (.15, .021, 1.30), 'interior_curtain')
    if mode == 'shutter':
        for side in (-1, 1):
            xx = x+side*.61
            hue = 'marine_frame' if index%3 else 'olive_cloth'
            detail.box((xx, y+.093, z), (.25, .089, 1.52), hue)
            for j in range(8):
                detail.box((xx, y+.148, z+(j-3.5)*.175), (.244, .034, .041), 'shutter_edge')


def balcony(detail, x, y, z, width, index):
    front = y+.86
    detail.box((x, y+.42, z-.90), (width, .94, .16), 'shell_stone')
    for xx in (x-width*.37, x+width*.37):
        detail.box((xx, y+.28, z-1.11), (.15, .44, .28), 'shell_stone')
    detail.box((x, front, z-.12), (width, .066, .056), 'bronze_frame')
    detail.box((x, front, z-.76), (width, .041, .046), 'marine_frame')
    bars = round(width/.15)
    for j in range(bars+1):
        xx = x+width*(j/bars-.5)
        detail.box((xx, front, z-.43), (.023, .039, .63), 'marine_frame')
    for xx in (x-width/2, x+width/2):
        detail.box((xx, y+.43, z-.12), (.053, .89, .055), 'bronze_frame')
        detail.box((xx, y+.42, z-.44), (.043, .87, .049), 'marine_frame')
    if index%2:
        xx = x-width*.26
        detail.box((xx, front-.14, z-.21), (.48, .25, .19), 'pottery_blue')
        for j in range(5):
            detail.oval((xx+(j-2)*.084, front-.14, z-.06+.019*(j%2)), (.088, .06, .08),
                        'young_leaf' if j%2 else 'leaf')
    if index%5 == 0:
        detail.box((x+width*.23, front+.026, z-.35), (.41, .018, .40), 'rust_cloth')


def building(asset, name, x, width, floors, wall, style, shop_names, variant):
    path, y = f'/Asset/Frontage/{name}', -10.85
    depth, start = 4.25, 4.05
    asset.box(path+'/Collider', (x,y-1.12,2.0), (width,2.3,4.0))
    asset.box(path+'/Foundation', (x,y-1.22,.17), (width+.08,2.65,.34), 'shell_stone')
    slab(asset, path+'/Fascia', (x,y-1.20,3.60), (width+.17,2.85,.91), .53, wall, textured=True)
    for i, sign in enumerate(shop_names):
        w = width/len(shop_names)
        storefront(asset, f'{path}/Shop_{i}', x+(i+.5-len(shop_names)/2)*w, w-.08, y, sign, variant*2+i)
    detail = Details()
    for level, count in enumerate(floors):
        w = width*.80**level
        facade = y-.45-.47*level
        full_height = 2.68*count
        slab(asset, f'{path}/Volume_{level}', (x,facade-depth/2,start+full_height/2),
             (w,depth,full_height), .74, wall, textured=True)
        for floor in range(count):
            z = start+1.37+floor*2.68
            bays = round(w/(1.83 if variant%2 else 1.66))
            for bay in range(bays):
                xx = x+(bay+.5-bays/2)*(w-.72)/bays
                index = 3*bay+floor+2*level+variant
                mode = 'shutter' if variant != 1 and index%4 != 0 else 'plain'
                upper_window(detail, xx, facade, z, index, mode)
                if (bay+floor+level+variant)%3 == 1 and (variant != 3 or level == 0):
                    balcony(detail, xx, facade, z, 1.39, index)
            if variant == 1:
                for side in (-1, 1):
                    xx = x+side*(w/2-.36)
                    detail.box((xx, facade-.018, z), (.21, .12, 2.49), 'shell_stone')
            slab(asset, f'{path}/Band_{level}_{floor}', (x,facade-depth/2,z+1.26),
                 (w+.25,depth+.22,.10), .80, 'shell_stone')
        start += full_height
        slab(asset, f'{path}/Cornice_{level}', (x,facade-depth/2,start-.03),
             (w+.49,depth+.53,.26), .88, style)
        if variant == 1:
            for i in range(round(w/.32)):
                xx = x-w/2+.45+i*.30
                detail.box((xx, facade+.20, start-.23), (.11, .34, .14), 'shell_stone')
    for dx in (-.35, 0, .35):
        detail.tube((x+dx,y-3.3,start+.12), (x+dx,y-3.3,start+1.45), .025, 'bronze_frame')
    slab(asset, path+'/RoofCap', (x,y-3.43,start+.12), (width*.54,3.05,.27), .74, 'brass')
    detail.write(asset, path+'/FacadeDetails')


def markets(asset):
    PALETTE.update({
        'stucco_rose': ((.55, .245, .176), .77, 0.), 'stucco_shell': ((.69, .55, .37), .77, 0.),
        'stucco_jade': ((.23, .41, .35), .78, 0.), 'stucco_blue': ((.24, .35, .43), .79, 0.),
        'shell_stone': ((.53, .47, .35), .80, 0.), 'sailcloth': ((.74, .64, .43), .88, 0.),
        'teal_cloth': ((.028, .29, .26), .89, 0.), 'saffron_cloth': ((.73, .34, .056), .84, 0.),
        'rust_cloth': ((.53, .12, .075), .87, 0.), 'wine_cloth': ((.30, .053, .092), .88, 0.),
        'olive_cloth': ((.22, .31, .09), .83, 0.), 'navy_cloth': ((.046, .17, .25), .84, 0.),
        'marine_frame': ((.04, .112, .111), .44, .37), 'bronze_frame': ((.139, .091, .043), .43, .56),
        'wine_frame': ((.22, .064, .085), .43, .24), 'shutter_edge': ((.084, .18, .14), .64, .14),
        'upper_glass': ((.052, .115, .155), .21, .19), 'transom_glass': ((.27, .37, .33), .24, .17),
        'interior_curtain': ((.49, .274, .13), .87, 0.), 'warm_window_light': ((.55, .24, .066), .5, 0.),
        'shop_light': ((.98, .55, .20), .29, 0.), 'shop_wood': ((.23, .112, .059), .64, 0.),
        'pottery_blue': ((.041, .26, .32), .33, .05), 'market_olive': ((.28, .38, .085), .74, 0.),
    })
    building(asset, 'FishMarket', -47.5, 12.1, (2,), 'stucco_jade', 'teal', ('NACRE', 'MARCHE'), 0)
    building(asset, 'Hotel', -33.65, 13.2, (2, 2, 1), 'stucco_shell', 'coral', ('green_city_77_', 'SOLANA'), 1)
    building(asset, 'Bistro', -20.2, 11.95, (2, 1), 'stucco_rose', 'teal', ('VERRE', 'CANTINE'), 2)
    building(asset, 'Station', -5.1, 12.8, (1, 1), 'stucco_blue', 'teal', ('POSTE', 'AURORA'), 3)
    stucco_maps(asset, ('stucco_rose', 'stucco_shell', 'stucco_jade', 'stucco_blue'))
    mast_x, mast_y = -34.15, -11.75
    beacon = Details()
    beacon.tube((mast_x,mast_y,17.10), (mast_x,mast_y,20.70), .055, 'brass')
    for i in range(13):
        angle = i*tau/13
        x, y = mast_x+.32*cos(angle), mast_y+.32*sin(angle)
        beacon.tube((x,y,20.25), (x,y,20.49), .073, 'amber_light')
    beacon.write(asset, '/Asset/Frontage/Beacon')
