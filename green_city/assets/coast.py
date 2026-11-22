"""Original waterfront beyond the robot's contact corridor, in world metres."""
import math
import random

from pxr import Gf, Usd, UsdGeom

from .terrace import terrace
from .trim import frieze
from .harbour import dress_port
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
                    for j in range(3):
                        asset.cylinder(path+f'/Ceramic_{j}',(x-.5+j*.42,-4.22,z-.33),
                                       .09+.018*j,.23,'paint' if j%2 else 'teal')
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
        word = WORDS[(style+floors if sign_index is None else sign_index) % len(WORDS)]
        PALETTE[word] = ((.07,.05,.04),.33,.1)
        asset.box('/Asset/Marquee',(0,-4.91,2.64),(4.2,.22,.91),word)
        from pxr import Sdf, UsdShade
        shader = UsdShade.Shader(asset.stage.GetPrimAtPath('/Asset/Materials/'+word+'/Surface'))
        shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).Set((1,.55,.22))
    asset.save()
    return name


def palm(root):
    asset = Asset(root/'palm.usda',(6,6,8),'palm',0)
    points, faces = [], []
    for ring in range(39):
        t = ring/38
        for j in range(12):
            a = math.tau*j/12
            radius = .14 + .12*(1-t)**3 + .023*(ring%2)
            points.append((.62*t*t + radius*math.cos(a),radius*math.sin(a),6.2*t))
            if ring:
                k = (ring-1)*12+j
                b = (ring-1)*12+(j+1)%12
                faces.append((k,b,b+12,k+12))
    asset.mesh('/Asset/Trunk',points,faces,'wood')
    rng = random.Random(602)
    for i in range(29):
        angle = i*2.39996+rng.uniform(-.17,.17)
        dx,dy = math.cos(angle),math.sin(angle)
        length = rng.uniform(2.35,3.65)
        tilt = 1.6*(i%4)/3
        points, faces = [], []
        for j in range(31):
            t = j/30
            bend = .4*t*t*math.sin(i)
            x,y = .62+dx*t*length-dy*bend,dy*t*length+dx*bend
            z = 6.17 + 1.8*math.sin(t*2.7) + (tilt-1.7)*t
            for side in (-1,1):
                w = side*(.06+.56*math.sin(math.pi*t)**.7)*rng.uniform(.68,1.12)
                k = len(points)
                points.extend([(x,y,z), (x+dx*.13,y+dy*.13,z+.015),
                               (x+dx*.37-dy*w,y+dy*.37+dx*w,z-.38*abs(w))])
                faces.append((k,k+1,k+2))
        leaf = asset.mesh(f'/Asset/Frond_{i}',points,faces,'young_leaf' if i%5==0 else 'leaf')
        UsdGeom.Mesh(leaf).CreateDoubleSidedAttr(True)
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
    coast.box('/Asset/Sea',(4,106,-.24),(440,184,.16),'water')
    coast.box('/Asset/Promenade',(8,-46,-.37),(288,119,.40),'asphalt')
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
        instance(coast.stage,f'/Asset/NorthArcade_{i}',building(root,i,3+i,True,5+i),(27.5+i*4,y,-.18),-90)
    palm(root)
    for i in range(24):
        x = -65 + (i//2)*12.2
        y = (10.7 if i%2 else -11.6) + rng.uniform(-.45,.45)
        scale = rng.uniform(.75,1.21)
        instance(coast.stage,f'/Asset/Palm_{i}','palm',(x,y,-.16),rng.uniform(0,360),(scale,)*3)
    if (root.parent/'originals/arcade.png').is_file():
        entrance_windows(coast,layout)
    PALETTE['distant_hill'] = ((.085,.15,.19),.94,0.)
    for ridge in range(3):
        points,faces=[],[]
        for i in range(100):
            x = -260+i*5.2
            h = 9+ridge*4 + 6*math.sin(i*.16+ridge)+4*math.cos(i*.29)+rng.uniform(-1.4,1.4)+2*math.sin(i*.51+ridge)
            for j,z in enumerate((-.5,h*.55,h,h*.72,-.5)):
                points.append((x,112+ridge*30+j*6+3*math.cos(i*.12),z*(.30+ridge*.085)))
                k=i*5+j
                if i and j:
                    faces.append((k-6,k-1,k,k-5))
        coast.mesh(f'/Asset/Ridge_{ridge}',points,faces,'distant_hill')
    for i in range(3):
        x,y= -48+i*13,58+i*2
        coast.box(f'/Asset/Wharf_{i}',(x,y,.3),(13,9,.8),'concrete')
        for j in range(2):
            coast.beam(f'/Asset/Mast_{i}_{j}',(x+j*3,y,0),(x+1.5,y,12),.22,'teal')
        coast.beam(f'/Asset/Jib_{i}',(x-4,y,11),(x+10,y,15),.28,'teal')
        coast.beam(f'/Asset/Cable_{i}',(x+9,y,14.6),(x+9,y,7),.025,'graphite')
    dress_port(coast,rng)
    coast.save()
    finish(root)
    write_inventory(root,layout)
