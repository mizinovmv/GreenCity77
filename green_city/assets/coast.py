"""Original waterfront beyond the robot's contact corridor, in world metres."""
import os
import subprocess
from pathlib import Path
import math
import random

from pxr import Gf, Sdf, Usd, UsdGeom, UsdShade

from .coastal_materials import coastal_surface
from .street_details import street_details
from .terrace import terrace
from .trim import frieze
from .harbour import dress_port
from .headland import ground
from .inventory import write_inventory
from .frontage import window, entrance_windows
from .geometry import Asset, PALETTE
from .finishes import WORDS, finish
from .pack import placements


def instance(stage, name, filename, position, angle=0., scale=(1., 1., 1.)):
    node = UsdGeom.Xform.Define(stage, name)
    node.GetPrim().GetReferences().AddReference('./' + filename + '.usda')
    node.AddTranslateOp().Set(Gf.Vec3d(*position))
    node.AddRotateZOp().Set(angle)
    node.AddScaleOp().Set(Gf.Vec3f(*scale))
    node.GetPrim().SetInstanceable(True)


def building(root, style, floors, detailed, sign_index=None):
    name = f'house_{style}_{floors}_{int(detailed)}'
    if sign_index is not None:
        name += f'_shop_{sign_index}'
    asset = Asset(root / (name + '.usda'), (10, 9, floors*3), 'stucco', 0)
    box = asset.box
    wall = ('coral', 'concrete', 'terrazzo')[style]
    box('/Asset/Core', (0, .3, floors*1.5), (10, 8.4, floors*3), wall)
    atlas = (root.parent/"originals/arcade.png").is_file()
    for floor in range(floors):
        z = floor*3 + 1.5
        for bay in range(4):
            x = (bay-1.5)*2.4
            path = f'/Asset/Bay_{floor}_{bay}'
            glass = 'amber_glass' if (floor*7+bay*11+style)%5 < 2 else 'glass'
            box(path+'/Glass', (x,-3.94,z), (1.92,.1,1.98), glass)
            if atlas:
                window(asset,path+'/Interior',[(x-1,-4.005,z-1),(x+1,-4.005,z-1),
                                               (x+1,-4.005,z+1),(x-1,-4.005,z+1)],bay+style+floor,floor>0)
            if detailed:
                box(path+'/Lintel',(x,-4.15,z+1.08),(2.25,.62,.18),wall)
                box(path+'/Mullion',(x+.18,-4.03,z),(.07,.12,2.02),'graphite')
                box(path+'/Pier',(x-1.08,-4.07,z),(.25,.46,2.84),wall)
                if floor==0:
                    box(path+'/DisplayShelf',(x,-4.25,z-.48),(1.8,.34,.055),'wood')
                    box(path+'/ShopPane',(x,-4.49,z),(1.90,.016,1.96),'shop_glazing')
                    display = (bay+style+(sign_index or 0))%3
                    if display==0:
                        for j in range(3):
                            asset.cylinder(path+f'/Ceramic_{j}',(x-.5+j*.42,-4.22,z-.33),
                                           .09+.018*j,.23,'paint' if j%2 else 'teal')
                    elif display==1:
                        box(path+'/BookcaseBack',(x,-4.07,z-.05),(1.82,.10,1.02),'wood')
                        box(path+'/UpperShelf',(x,-4.22,z+.29),(1.82,.34,.045),'paint')
                        for j in range(6):
                            box(path+f'/Book_{j}',(x-.65+j*.18,-4.26,z-.30),
                                (.14,.22,.28+.06*(j%3)),('coral','teal','wood')[j%3])
                    else:
                        box(path+'/FabricLining',(x,-4.08,z),(1.83,.09,1.70),'coral')
                        for j in range(2):
                            box(path+f'/Frame_{j}',(x-.42+j*.86,-4.20,z+.08),
                                (.68,.08,.96),'wood')
                            box(path+f'/Print_{j}',(x-.42+j*.86,-4.25,z+.08),
                                (.55,.025,.82),'teal' if j else 'paint')
                elif (bay+floor+style)%3==0:
                    width=.40+.10*(floor%3)
                    box(path+'/Shutter',(x-.94+width/2,-4.13,z),(width,.12,1.94),'wood')
                if (bay+floor+style)%3 != 1:
                    box(path+'/Balcony',(x,-4.51,z-1.12),(2.4,1.36,.17),'terrazzo')
                    box(path+'/Rail',(x,-5.10,z-.31),(2.34,.06,.07),'graphite')
                    for j in range(8):
                        box(path+f'/Bar_{j}',(x-1.12+j*.32,-5.1,z-.70),(.032,.038,.82),'graphite')
        if detailed:
            frieze(asset,floor,style,z+1.43)
        box(f'/Asset/Course_{floor}', (0,0,z+1.43),(10.3,9.25,.18),'terrazzo')
    box('/Asset/RoofTank', (2,1,3*floors+.82),(2.7,2.1,1.64),'graphite')
    if detailed:
        # A sheltered side entry gives the storefront row a different end bay.
        entry_x = -3.6 if style%2 else 3.6
        box('/Asset/EntryHood',(entry_x,-4.43,2.73),(2.43,1.08,.15),'teal')
        for side in (-1,1):
            box(f'/Asset/EntryJamb_{side+1}',(entry_x+.99*side,-4.32,1.24),
                (.15,.70,2.48),'wood')
        box('/Asset/EntryPull',(entry_x+.70,-4.53,1.15),(.04,.10,.39),'steel')
        word = WORDS[(style+floors if sign_index is None else sign_index) % len(WORDS)]
        PALETTE[word] = ((.07,.05,.04),.33,.1)
        asset.box('/Asset/Marquee',(0,-4.91,2.64),(4.2,.22,.91),word)
        from pxr import Sdf, UsdShade
        shader = UsdShade.Shader(asset.stage.GetPrimAtPath('/Asset/Materials/'+word+'/Surface'))
        shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).Set((1,.55,.22))
    asset.save()
    return name


def palm_leaflet(origin, along, side, span, sweep, width, colour, maturity):
    """Build a tapered, folded blade with a raised midrib and a drooping tip."""
    x, y, z = origin
    dx, dy = along
    points, colours = [origin], [colour]
    for t in (.18, .38, .61, .81):
        advance = sweep * t ** 1.25
        outward = side * span * t
        r = width * math.sin(math.pi * t) ** .77
        height = z + .04 * math.sin(math.pi * t) - span * (.31 + .28 * maturity) * t ** 2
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


def palm(root, variant):
    asset = Asset(root/f'palm_{variant}.usda',(6,6,8),'palm',0)
    points, faces = [], []
    for ring in range(39):
        t = ring/38
        for j in range(12):
            a = math.tau*j/12
            radius = .135 + .23*(1-t)**7 + .014*math.cos(3*a+ring*.57) + .009*math.sin(7*a-ring)
            points.append(((.62+.25*variant)*t*t + radius*math.cos(a),radius*math.sin(a),6.2*t))
            if ring:
                k = (ring-1)*12+j
                b = (ring-1)*12+(j+1)%12
                faces.append((k,b,b+12,k+12))
    PALETTE['bark']=((.16,.12,.087),.86,0.)
    trunk=asset.mesh('/Asset/Trunk',points,faces,'bark')
    coords=[]
    for face in faces:
        j=face[0]%12
        t=face[0]//12/38
        coords.extend(((j/12,t*4),((j+1)/12,t*4),((j+1)/12,(t+1/38)*4),(j/12,(t+1/38)*4)))
    coastal_surface(asset,trunk,'bark','palm_bark.jpg',coords,'faceVarying',(.57,.55,.49))
    rng = random.Random(602+variant)
    for i in range(36):
        angle = i*2.39996+rng.uniform(-.17,.17)
        dx,dy = math.cos(angle),math.sin(angle)
        length = rng.uniform(2.35,3.65)
        tilt = 2.1*(i%5)/4 + rng.uniform(-.3,.3)
        points, faces, colours = [], [], []
        material = 'young_leaf' if i % 5 == 0 else 'leaf'
        green = PALETTE[material][0]
        for j in range(23):
            t = j/23
            bend = .4*t*t*math.sin(i)
            x,y = .62+.25*variant+dx*t*length-dy*bend,dy*t*length+dx*bend
            z = 6.17 + 1.8*math.sin(t*2.7) + (tilt-1.7)*t
            k = len(points)
            points.extend([(x-dy*.025,y+dx*.025,z),(x+dy*.025,y-dx*.025,z)])
            colours.extend(((.14, .20, .042), (.14, .20, .042)))
            if j:
                faces.append((last,last+1,k+1,k))
            last = k
            for side in (-1,1):
                span = (.08+.54*math.sin(math.pi*t)**.68)*rng.uniform(.83,1.13)
                sweep = .12 + .32*t + .12*rng.random()
                width = (.026 + .049*math.sin(math.pi*t)) * rng.uniform(.90, 1.12)
                tint = rng.uniform(.65, .94)
                maturity = .23 + .76 * t if i % 5 else .19 + .34 * t
                blade, surface, tones = palm_leaflet(
                    (x, y, z - (.008 if side > 0 else 0.)), (dx, dy), side,
                    span, sweep, width, tuple(tint * channel for channel in green), maturity,
                )
                k = len(points)
                points.extend(blade)
                colours.extend(tones)
                faces.extend(tuple(k + index for index in face) for face in surface)
        leaf = UsdGeom.Mesh(asset.mesh(f'/Asset/Frond_{i}', points, faces, material))
        leaf.CreateDoubleSidedAttr(True)
        leaf.CreateDisplayColorPrimvar('vertex').Set(colours)
        vertices = [Gf.Vec3f(*point) for point in points]
        normals = [Gf.Vec3f(0.) for _ in points]
        for a, b, c, *rest in faces:
            normal = Gf.Cross(vertices[b] - vertices[a], vertices[c] - vertices[a])
            for index in (a, b, c, *rest):
                normals[index] += normal
        leaf.CreateNormalsAttr([normal.GetNormalized() for normal in normals])
        leaf.SetNormalsInterpolation('vertex')
    for material in ('leaf', 'young_leaf'):
        path = f'/Asset/Materials/{material}'
        shader = UsdShade.Shader.Get(asset.stage, path + '/Surface')
        shade = UsdShade.Shader.Define(asset.stage, path + '/LeafColor')
        shade.CreateIdAttr('UsdPrimvarReader_float3')
        shade.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('displayColor')
        shader.GetInput('diffuseColor').ConnectToSource(shade.CreateOutput('result', Sdf.ValueTypeNames.Float3))
        shader.CreateInput('clearcoat', Sdf.ValueTypeNames.Float).Set(.16)
        shader.CreateInput('clearcoatRoughness', Sdf.ValueTypeNames.Float).Set(.31)
    asset.save()


def write_surroundings(root, layout):
    rng = random.Random(390)
    coast = Asset(root/'surroundings.usda',(320,240,45),'coast',0)
    for name, model, center in placements(layout, distant=True):
        filename = model + '_scenery'
        source = Usd.Stage.Open(str(root/(model+'.usda')))
        stage = Usd.Stage.Open(source.Flatten())
        stage.RemovePrim('/Asset/Collision')
        stage.GetRootLayer().Export(str(root/(filename+'.usda')))
        instance(coast.stage,'/Asset/'+name, filename, center)
    from .sea import sea
    sea(coast)
    coast.box('/Asset/Promenade',(8,-46,-.37),(288,119,.40),'asphalt')
    # Pale coping and vertical masonry separate the planted walk from the water.
    for segment in range(60):
        x=-137+segment*4.8
        coast.box(f'/Asset/Seawall_{segment}',(x,13.36,-.34),(4.79,.65,1.04),'terrazzo')
        coast.box(f'/Asset/Coping_{segment}',(x,13.35,.20),(4.79,.82,.12),'concrete')
    for i in range(12):
        x=-65+i*12.2
        coast.cylinder(f'/Asset/TreeWell_{i}',(x,10.7,-.13),1.27,.17,'soil')
    templates = {}
    for row, y in enumerate((-19,-38,-63)):
        for i in range(-7,8):
            x = i*11.1
            floors = rng.choice((3,4,5,7))
            style = rng.randrange(3)
            detail = abs(x)<42 and row==0
            key = (style,floors,detail)
            if key not in templates:
                templates[key] = building(root,*key)
            instance(coast.stage,f'/Asset/Block_{row}_{i+7}',templates[key],(x,y,-.18),180)
    entry_wing = building(root,1,3,True,0)
    instance(coast.stage,'/Asset/EntryWing', entry_wing,(27.6,0,-.18),-90)
    for i in range(1,5):
        instance(coast.stage,f'/Asset/EntryArcade_{i}',building(root,i%3,3+i%2,True,i),
                 (26+(i%2)*.65, -i*10.25,-.18),-90)
    terrace(root)
    for i,y in enumerate((-7.9,-13.4,-19.6)):
        instance(coast.stage,f'/Asset/Cafe_{i}','terrace',(19.6,y,-.14),90)
    for i,y in enumerate((7.8,12.7)):
        instance(coast.stage,f'/Asset/NorthArcade_{i}',building(root,i,4+2*i,True,5+i),(27.5+i*3.3,y+i*1.2,-.18),-90)
    for variant in range(3):
        palm(root, variant)
    for i in range(24):
        x = -65 + (i//2)*12.2
        y = (10.7 if i%2 else -11.6) + rng.uniform(-.45,.45)
        scale = rng.uniform(.75,1.21)
        instance(coast.stage,f'/Asset/Palm_{i}',f'palm_{i%3}',(x,y,-.16),rng.uniform(0,360),(scale,)*3)
    if (root.parent/'originals/arcade.png').is_file():
        entrance_windows(coast,layout)
    blender = os.environ.get('GREEN_CITY_BLENDER')
    if blender:
        recipe = Path(__file__).resolve().parents[2]/'scripts/build_quay_furniture.py'
        subprocess.run([blender,'--background','--factory-startup','--threads','2',
                        '--python-exit-code','1','--python',str(recipe),'--',
                        str((root/'quay_furniture.usdc').resolve())],check=True)
        for i,(x,y) in enumerate(((9,8.6),(-8,8.6),(17.4,-6.6))):
            prop = UsdGeom.Xform.Define(coast.stage,f'/Asset/CycleGarden_{i}')
            prop.GetPrim().GetReferences().AddReference('./quay_furniture.usdc','/Furnishings')
            prop.AddTranslateOp().Set((x,y,-.15))
            prop.GetPrim().SetInstanceable(True)
        pine = recipe.with_name('build_coastal_pine.py')
        subprocess.run([blender,'--background','--factory-startup','--threads','2',
                        '--python-exit-code','1','--python',str(pine),'--',
                        str((root/'pine.usdc').resolve())],check=True)
        grove = random.Random(117)
        for i in range(96):
            tier = i%3
            x = grove.uniform(-194,194)
            y = 90+tier*27+grove.choice((.2,17.9,20.6))+grove.uniform(-.9,.9)
            tree = UsdGeom.Xform.Define(coast.stage,f'/Asset/StonePine_{i}')
            tree.GetPrim().GetReferences().AddReference('./pine.usdc','/Pine')
            tree.AddTranslateOp().Set((x,y,ground(x,y,tier)-.15))
            tree.AddRotateZOp().Set(grove.uniform(-150,150))
            scale = grove.uniform(.7,1.48)
            tree.AddScaleOp().Set((scale,scale,scale*grove.uniform(.86,1.12)))
            tree.GetPrim().SetInstanceable(True)
        tug = recipe.with_name('build_harbour_tug.py')
        subprocess.run([blender,'--background','--factory-startup','--threads','2',
                        '--python-exit-code','1','--python',str(tug),'--',
                        str((root/'tug.usdc').resolve())],check=True)
        for i,(x,y,heading,scale) in enumerate(((-12,42,153,.87),(-41,48,-8,1.12))):
            node=UsdGeom.Xform.Define(coast.stage,f'/Asset/Tug_{i}')
            node.GetPrim().GetReferences().AddReference('./tug.usdc','/Tug')
            node.AddTranslateOp().Set((x,y,-.26))
            node.AddRotateZOp().Set(heading)
            node.AddScaleOp().Set((scale,)*3)
            node.GetPrim().SetInstanceable(True)
    dress_port(coast,rng,with_tugs=bool(blender))
    street_details(coast,rng)
    coast.save()
    finish(root)
    write_inventory(root,layout)
