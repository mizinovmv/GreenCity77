"""Port structures and terraced hillside, in world metres."""
from math import cos, sin

from pxr import UsdGeom

from .coastal_materials import coastal_surface
from .geometry import PALETTE
from .dockyard import COATINGS, jib
from .headland import ground, neighbourhood


def crane(a, x, y, n):
    path = f'/Asset/Gantry_{n}'
    for side in (-1, 1):
        offset = side * 1.35
        for foot in (-1, 1):
            a.beam(f'{path}/Leg_{side+1}_{foot+1}', (x+foot*3,y+offset,.9),
                   (x+foot*1.4,y+offset,8.4),.24,'dock_steel')
        a.box(f'{path}/Rail_{side+1}',(x,y+offset,.98),(7,.52,.55),'graphite')
        for level in (0, 1):
            z = 10.1+level*1.4
            a.beam(f'{path}/Chord_{side+1}_{level}',(x-5,y+offset,z),
                   (x+12,y+offset,z+4.3),.12,'dock_steel')
        for j in range(12):
            t = j/12
            z = 10.1+4.3*t
            a.beam(f'{path}/Web_{side+1}_{j}',(x-5+17*t,y+offset,z+1.4*(j%2)),
                   (x-5+17*(j+1)/12,y+offset,z+4.3/12+1.4*((j+1)%2)),.085,'dock_steel')
        a.beam(f'{path}/Stay_{side+1}',(x-3,y+offset,10),(x+1,y+offset,15.6),.13,'dock_steel')
        a.beam(f'{path}/Tie_{side+1}',(x+1,y+offset,15.6),(x+11,y+offset,14.4),.06,'steel')
        a.beam(f'{path}/Fall_{side+1}',(x+11,y+offset,14.1),(x+11,y+offset,6),.045,'graphite')
    a.cylinder(path+'/Beacon',(x+1,y,15.82),.15,.34,'amber_light')
    a.box(path+'/Head',(x,y,8.9),(5.8,3.7,1.4),'dock_steel')
    a.box(path+'/Cab',(x+2,y-1.4,10.45),(2.1,1.7,1.8),'glass')
    a.box(path+'/Counterweight',(x-3.2,y,10.5),(3.2,3.3,2.6),'shadow')
    a.box(path+'/Spreader',(x+11,y,5.9),(1.3,3.1,.4),'paint')


def dress_port(a, rng, *, with_tugs=False):
    PALETTE.update(dock_steel=((.21,.27,.26),.57,.42),
                   oxidized=((.17,.066,.042),.77,.15),
                   mist=((.13,.18,.215),.94,0), scrub=((.13,.21,.18),.91,0))
    # The western ridge descends into a long, low spit across the outer bay.
    points, faces = [], []
    for i in range(161):
        x = -992+i*5.2
        y = 134+9*sin(x*.017)
        crest = 12.4+1.8*sin(x*.045)+2.3*cos(x*.023)+.54*sin(x*.12)
        for dy, height in ((-11,-1.2),(0,crest*.43),(11,crest),(20,crest*.72),(32,-1.2)):
            points.append((x,y+dy,height))
        if i:
            for j in range(4):
                k=i*5+j
                faces.append((k-5,k,k+1,k-4))
    PALETTE['slate'] = ((.16,.19,.22),.98,0.)
    spit = UsdGeom.Mesh(a.mesh('/Asset/Ridge_West',points,faces,'slate'))
    spit.CreateSubdivisionSchemeAttr('catmullClark')
    for tier in range(3):
        points, faces = [], []
        coords=[]
        for j in range(29):
            for i in range(221):
                x=-260+i*2.4
                y=89+27*tier+j*30/28
                height = ground(x,y,tier)
                points.append((x,y,height))
                coords.append((x*.077,(y+.51*height)*.077))
                k=len(points)-1
                if i and j:
                    faces.append((k-222,k-221,k,k-1))
        key=f'terrain_{tier}'
        PALETTE[key]=((.12,.17,.16),.96,0.)
        ridge_mesh=a.mesh(f'/Asset/Ridge_{tier}',points,faces,key)
        coastal_surface(a,ridge_mesh,key,'rocky_terrain_02.jpg',coords,'vertex',
                        (.43+tier*.028,.47+tier*.036,.45+tier*.052))
        neighbourhood(a,rng,tier)
    a.box('/Asset/Wharf',(-30,58,.55),(64,12,1.15),'concrete')
    # The working quay joins the foot of the headland behind the freight yard.
    a.box('/Asset/WharfApron',(-30,77,.20),(64,30,.9),'concrete')
    for j in range(28):
        x=-60+j*2.22
        a.cylinder(f'/Asset/Pile_{j}',(x,52.2,-.1),.28,2,'wood')
        if j%3==0:
            a.cylinder(f'/Asset/Fender_{j}',(x,51.93,.51),.50,.28,'rubber',axis='Y')
    for i in range(3):
        build = crane if i==1 else jib
        build(a,-54+i*18,54+i%2*2,i)
    for word in COATINGS:
        PALETTE[word]=((.3,.2,.16),.68,.16)
    for j in range(2):
        for i in range(10):
            x,y=-59+i*6.25,57+j*2.65
            for k in range(rng.randint(1,3)):
                p=f'/Asset/Cargo_{j}_{i}_{k}'
                shade=rng.choice(tuple(COATINGS))
                a.box(p+'/Shell',(x,y,2.33+2.4*k),(6,2.42,2.4),shade)
                for side in (-1,1):
                    a.box(p+f'/Frame_{side+1}',(x,y-1.22,2.33+2.4*k+side*1.14),
                          (6.04,.094,.10),'oxidized')
    for i,(x,y,s) in enumerate(((-32,48,1.),(-9,43,.64),(-58,45,.83))):
        if with_tugs and i<2:
            continue
        p=f'/Asset/Coaster_{i}'
        sections=[(-9,1.24),(-7.9,1.94),(-5,2.15),(3.7,2.15),(6.7,1.55),(10,.06)]
        hull=[(x+s*along,y+s*side*width*flare,(z+max(along-4.,0)*.083)*s) for z,flare in ((-.36,.75),(1.52,1))
              for along,width in sections for side in (-1,1)]
        faces=[(j,j+2,j+14,j+12) for j in range(0,10,2)]
        faces += [(j+12,j+14,j+2,j) for j in range(1,11,2)]
        faces += [(j,j+2,j+3,j+1) for j in range(12,22,2)]
        a.mesh(p+'/Hull',hull,faces+[(0,12,13,1),(10,11,23,22)],'dock_steel')
        for j,(dx,z,l,w,h,mat) in enumerate(((-5.5,2.35,4.1,3.2,1.7,'paint'),
                (-5.8,3.42,3.25,3.4,.52,'glass'),(-5.8,3.78,3.7,3.65,.2,'paint'),
                (-7,4.1,.7,.8,1.4,'graphite'),(2.2,1.8,8.5,3,.53,'oxidized'))):
            a.box(p+f'/Deck_{j}',(x+dx*s,y,z*s),(l*s,w*s,h*s),mat)

        for j in range(7):
            a.cylinder(p+f'/Porthole_{j}',(x+(j-4)*1.21*s,y-2.15*s,1.07*s),
                       .13*s,.06*s,'glass',axis='Y')
        a.beam(p+'/Mast',(x+4*s,y,1.8*s),(x+4*s,y,6.8*s),.075*s,'graphite')
        a.beam(p+'/Stay',(x+4*s,y,6.5*s),(x+8.8*s,y,1.5*s),.025*s,'steel')
        a.cylinder(p+'/Beacon',(x+4*s,y,6.86*s),.09*s,.16*s,'amber_light')
        for side in (-1,1):
            for j in range(8):
                a.beam(p+f'/Stanchion_{side+1}_{j}',(x+(j-4)*1.2*s,y+side*2.03*s,1.52*s),
                       (x+(j-4)*1.2*s,y+side*2.03*s,2.12*s),.035*s,'paint')
            a.beam(p+f'/Rail_{side+1}',(x-4.8*s,y+side*2.03*s,2.12*s),
                   (x+3.6*s,y+side*2.03*s,2.12*s),.039*s,'paint')
