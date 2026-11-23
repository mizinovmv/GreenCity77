"""Stepped stucco, glass, awnings and wayfinding for the Darsena market."""
from math import cos, pi, sin, tau

from PIL import Image, ImageDraw, ImageFont
from pxr import Sdf, UsdGeom, UsdShade

from .geometry import PALETTE


def rounded_outline(width, depth, radius):
    for i, (x, y) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for j in range(6):
            angle = (i+j/5)*pi/2
            yield (x*(width/2-radius)+radius*cos(angle), y*(depth/2-radius)+radius*sin(angle))


def slab(asset, path, center, size, radius, material):
    x, y, z = center
    w, d, h = size
    outline = list(rounded_outline(w, d, radius))
    n = len(outline)
    points = [(x+u, y+v, z+level*h/2) for level in (-1, 1) for u, v in outline]
    faces = [(i, (i+1) % n, (i+1) % n+n, i+n) for i in range(n)]
    return asset.mesh(path, points, [*faces, tuple(range(n, 2*n)), tuple(reversed(range(n)))], material)


def lettered_panel(asset, path, text, center, size, *, accent, reverse=False):
    """Paint a high-resolution unique sign and UV-map the visible panel."""
    x, y, z = center
    w, h = size
    key = 'sign_' + path.rsplit('/', 1)[-1].lower()
    folder = asset.path.parent/'darsena_maps'
    folder.mkdir(exist_ok=True)
    image = Image.new('RGB', (1024, 240), (15, 29, 37))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((14, 17, 1010, 224), 24, outline=accent, width=6)
    for xx in (45, 979):
        draw.polygon(((xx, 101), (xx+11, 120), (xx, 139), (xx-11, 120)), fill=accent)
    font = ImageFont.load_default(size=min(145, 1130//len(text)))
    draw.text((512, 121), text, font=font, fill=(255, 237, 199), anchor='mm')
    image.save(folder/(key+'.png'))
    PALETTE[key] = ((.025, .039, .048), .42, .12)
    sign = asset.mesh(path, [(x+w/2,y,z-h/2), (x-w/2,y,z-h/2),
                             (x-w/2,y,z+h/2), (x+w/2,y,z+h/2)], [(0,1,2,3)], key)
    if reverse:
        UsdGeom.Mesh(sign).GetFaceVertexIndicesAttr().Set([3, 2, 1, 0])
    uv = [(1,0), (0,0), (0,1), (1,1)] if reverse else [(0,0), (1,0), (1,1), (0,1)]
    UsdGeom.PrimvarsAPI(sign).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, 'vertex').Set(uv)
    path = f'/Asset/Materials/{key}'
    shader = UsdShade.Shader.Get(asset.stage, path+'/Surface')
    uv_reader = UsdShade.Shader.Define(asset.stage, path+'/UV')
    uv_reader.CreateIdAttr('UsdPrimvarReader_float2')
    uv_reader.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('st')
    tex = UsdShade.Shader.Define(asset.stage, path+'/Ink')
    tex.CreateIdAttr('UsdUVTexture')
    tex.CreateInput('file', Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(f'./darsena_maps/{key}.png'))
    tex.CreateInput('st', Sdf.ValueTypeNames.Float2).ConnectToSource(uv_reader.CreateOutput('result', Sdf.ValueTypeNames.Float2))
    tex.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('sRGB')
    tex.CreateInput('wrapS', Sdf.ValueTypeNames.Token).Set('clamp')
    tex.CreateInput('wrapT', Sdf.ValueTypeNames.Token).Set('clamp')
    shader.GetInput('diffuseColor').ConnectToSource(tex.CreateOutput('rgb', Sdf.ValueTypeNames.Float3))
    emission = UsdShade.Shader.Define(asset.stage, path+'/Backlight')
    emission.CreateIdAttr('UsdUVTexture')
    for name in ('file', 'st', 'sourceColorSpace', 'wrapS', 'wrapT'):
        emission.CreateInput(name, tex.GetInput(name).GetTypeName())
    for name in ('file', 'sourceColorSpace', 'wrapS', 'wrapT'):
        emission.GetInput(name).Set(tex.GetInput(name).Get())
    emission.GetInput('st').ConnectToSource(uv_reader.CreateOutput('result', Sdf.ValueTypeNames.Float2))
    emission.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set((.65,.65,.65,1))
    shader.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(
        emission.CreateOutput('rgb', Sdf.ValueTypeNames.Float3))


def awning(asset, path, x0, x1, facade, z, main):
    n = round((x1-x0)/.48)
    for i in range(n):
        left, right = x0+(x1-x0)*i/n, x0+(x1-x0)*(i+1)/n
        hue = main if i % 4 in (0, 1, 2) else 'sailcloth'
        points = [(x, facade+d, z-h) for d,h in ((0,0), (.42,.04), (.9,.19), (1.28,.46)) for x in (left,right)]
        panel = asset.mesh(f'{path}/Panel_{i}', points, [(0,1,3,2), (2,3,5,4), (4,5,7,6)], hue)
        UsdGeom.Mesh(panel).CreateDoubleSidedAttr(True)
        asset.box(f'{path}/Valance_{i}', ((left+right)/2,facade+1.28,z-.54), (right-left,.045,.18), hue)
    asset.beam(path+'/FrontRail', (x0,facade+1.27,z-.46), (x1,facade+1.27,z-.46), .025, 'graphite')


def shop(asset, path, x, w, y, name, wall, awning_hue):
    asset.box(path+'/Interior', (x,y-.46,1.45), (w-.18,.15,2.9), 'shadow')
    asset.box(path+'/Counter', (x,y-.19,.78), (w-.38,.34,.82), 'wood')
    for i in range(4):
        xx = x+(i-1.5)*(w-.5)/4
        asset.box(f'{path}/Shelf_{i}', (xx,y-.23,1.22), ((w-.5)/4,.30,.065), 'paint')
        for j in range(3):
            asset.cylinder(f'{path}/Jar_{i}_{j}', (xx-.13+j*.13,y-.14,1.35+.02*((i+j)%3)),
                           .055,.16,('amber_glass','teal','coral')[(i+2*j)%3])
    asset.box(path+'/ShowGlass', (x,y+.012,1.48), (w-.22,.019,2.79), 'shop_glazing')
    for i, xx in enumerate((x-w/2, x-w*.16, x+w*.16, x+w/2)):
        asset.box(f'{path}/Pier_{i}', (xx,y+.047,1.52), (.14,.27,3.04), wall if i in (0,3) else 'graphite')
    awning(asset, path+'/Awning', x-w*.47, x+w*.47, y, 3.04, awning_hue)
    asset.box(path+'/SignBack', (x,y+.37,3.53), (w*.82,.20,.69), 'brass')
    lettered_panel(asset,path+'/Marquee_'+name.lower().replace(' ', '_'), name,
                   (x,y+.48,3.53), (w*.78,.58), accent=(113,217,203))


def building(asset, name, x, width, floors, wall, style, shop_names):
    path, y = f'/Asset/Frontage/{name}', -10.85
    depth, start = 4.25, 4.05
    asset.box(path+'/Collider', (x,y-1.12,2.0), (width,2.3,4.0))
    asset.box(path+'/Foundation', (x,y-1.22,.17), (width+.08,2.65,.34), 'terrazzo')
    slab(asset,path+'/Fascia',(x,y-1.20,3.60),(width+.17,2.85,.91),.53,wall)
    for i, sign in enumerate(shop_names):
        w = width/len(shop_names)
        shop(asset,f'{path}/Shop_{i}',x+(i+.5-len(shop_names)/2)*w,w-.08,y,sign,wall,style)
    for level, count in enumerate(floors):
        w = width*.80**level
        facade = y-.45-.47*level
        full_height = 2.68*count
        slab(asset,path+f'/Volume_{level}',(x,facade-depth/2,start+full_height/2),
             (w,depth,full_height),.74,wall)
        for f in range(count):
            z = start+1.37+f*2.68
            bays = round(w/1.56)
            for bay in range(bays):
                xx = x+(bay+.5-bays/2)*(w-1.0)/bays
                window=f'{path}/Window_{level}_{f}_{bay}'
                asset.box(window+'/Recess',(xx,facade+.029,z),(.96,.13,1.72),'graphite')
                glass = 'amber_glass' if (2*bay+f+level)%5==2 else 'blue_window'
                asset.box(window+'/Glazing',(xx,facade+.10,z),(.81,.035,1.48),glass)
                asset.box(window+'/Transom',(xx,facade+.16,z+.37),(.89,.07,.048),'brass')
                asset.box(window+'/Sill',(xx,facade+.19,z-.78),(1.02,.34,.085),'sailcloth')
            slab(asset,path+f'/Band_{level}_{f}',(x,facade-depth/2,z+1.23),
                 (w+.25,depth+.22,.12),.80,'sailcloth')
        start += full_height
        slab(asset,path+f'/Cornice_{level}',(x,facade-depth/2,start-.03),
             (w+.56,depth+.53,.29),.98,style)
    slab(asset,path+'/RoofCap',(x,y-3.43,start+.12),(width*.54,3.05,.27),.74,'brass')
    for dx in (-.35, 0, .35):
        asset.cylinder(f'{path}/Antenna_{dx+1}'.replace('.', '_'), (x+dx,y-3.3,start+.78), .029, 1.35, 'graphite')


def markets(asset):
    building(asset, 'FishMarket', -47.5, 12.1, (2,), 'stucco_jade', 'teal', ('NACRE', 'MARCHE'))
    building(asset, 'Hotel', -33.65, 13.2, (2, 2, 1), 'stucco_shell', 'coral', ('DARSENA', 'SOLANA'))
    building(asset, 'Bistro', -20.2, 11.95, (2, 1), 'stucco_rose', 'teal', ('VERRE', 'CANTINE'))
    building(asset, 'Station', -5.1, 12.8, (1, 1), 'stucco_jade', 'teal', ('POSTE', 'AURORA'))
    mast_x, mast_y = -34.15, -11.75
    asset.cylinder('/Asset/Frontage/Beacon/Mast',(mast_x,mast_y,18.9),.055,3.6,'brass')
    for i in range(13):
        angle = i*tau/13
        pos = (mast_x+.32*cos(angle),mast_y+.32*sin(angle),20.37)
        asset.cylinder(f'/Asset/Frontage/Beacon/Glass_{i}',pos,.073,.24,'amber_light')
