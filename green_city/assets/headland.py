"""Terraced coastal neighbourhood, built in batches by finish."""
from collections import defaultdict
from math import cos, pi, sin

from .geometry import PALETTE


def ground(x, y, tier):
    phase = (y - 89 - tier*27)*pi/30
    ridge = 7+tier*6+2.8*sin(x*.049+tier)+1.7*cos(x*.082-tier)
    return ridge*sin(phase)-.6+.32*sin(x*.21+y*.18)


def neighbourhood(asset, rng, tier):
    batches = defaultdict(lambda: ([], []))
    haze = (.33, .33, .35)
    colors = {'Lime':(.57,.45,.31),'Marble':(.65,.59,.48),'Rose':(.46,.25,.19),
              'Sage':(.32,.39,.33),'Roof':(.31,.14,.083),'Shale':(.20,.23,.23),
              'Stucco':(.43,.39,.31),'Pine':(.055,.14,.11),'Olive':(.18,.24,.14),
              'Recess':(.095,.12,.13),'Lane':(.22,.22,.21)}
    for name, color in colors.items():
        fade = .035+tier*.08
        PALETTE[f'{name}{tier}'] = (tuple(v*.32*(1-fade)+h*fade for v,h in zip(color,haze)),.84,0.)

    def surface(name, vertices, polygons):
        points, faces = batches[name]
        start = len(points)
        points.extend(vertices)
        faces.extend(tuple(start+i for i in face) for face in polygons)

    def block(name,x,y,z,w,d,h):
        vertices = [(x+sx*w/2,y+sy*d/2,z+dz*h) for dz in (0,1)
                    for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
        surface(name,vertices,[(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)])

    for row in range(3):
        def lane(x):
            return 92+tier*27+row*4.9+1.4*sin(x*.079+row)+.85*cos(x*.12-tier)

        for i in range(170):
            x = -202+i*2.4
            bank = []
            for xx in (x,x+2.4):
                y = lane(xx)
                z = ground(xx,y+1.2,tier)+.28
                bank.extend(((xx,y-.9,z-2.5),(xx,y-.9,z),(xx,y+1.1,z)))
            surface('Stucco',bank,[(0,3,4,1)])
            surface('Lane',bank,[(1,4,5,2)])
        x = -197.
        while x < 194:
            w,d = rng.uniform(2.7,6.4),rng.uniform(2.4,3.7)
            y = lane(x)+1.3+d/2
            z = ground(x,y,tier)-.9
            floors = rng.choices((1,2,3,4),weights=(3,6,3,1))[0]
            h = 1.25+floors*1.22
            block(rng.choice(('Lime','Marble','Rose','Sage')),x,y,z,w,d,h)
            roof = z+h
            if rng.random()<.72:
                verts=[(x+dx*w,y+dy*d,roof+dz) for dy in (-.55,.55)
                       for dx,dz in ((-.58,0),(-.08,d*.41),(.58,0))]
                surface('Roof',verts,[(0,1,4,3),(1,2,5,4),(0,2,1),(3,4,5)])
            else:
                block('Stucco',x,y,roof,w+.15,d+.15,.14)
                block('Marble',x+.18*w,y,roof+.14,.4*w,.62*d,.65)
            # Deep eaves and projecting loggias cast shadows across sunny plaster.
            front = y-d/2
            block('Shale',x,front-.12,roof-.18,w+.22,.42,.18)
            if floors>=2 and rng.random()<.52:
                block('Roof',x,front-.40,roof-1.38,w*.78,.85,.19)
                for edge in (-1,1):
                    block('Stucco',x+edge*w*.37,front-.73,roof-1.19,.16,.16,1.05)
            bays = max(1, int(w/rng.uniform(1.15,2.5)))
            pitch = w/bays
            opening = pitch*rng.uniform(.32,.62)
            height = rng.uniform(.53,.92)
            if floors > 2 and rng.random()<.48:
                block('Shale',x-.25*w,y,roof,.38,.45,rng.uniform(.55,1.2))
            for floor in range(floors):
                for bay in range(bays):
                    xx=x-w/2+(bay+.5)*pitch
                    block('amber_light' if rng.random()<.09 else 'Recess',
                          xx,y-d/2-.02,z+1.45+floor*1.22,opening,.06,height)
            x += w+rng.uniform(.8,3.8)
    for i in range(720):
        x = rng.uniform(-206,206)
        y = 89+tier*27+rng.uniform(.5,24)
        if y<104+tier*27 and abs(sin(x*.09+y*.4))<.69:
            continue
        h = rng.uniform(1.6,4.7)
        z = ground(x,y,tier)
        block('Shale',x,y,z,.21,.21,h*.88)
        spread = rng.uniform(.42,1.35)
        columnar = rng.random()<.38
        spread *= .60 if columnar else 1.3
        for lobe in range(rng.randint(3,6)):
            xx,yy=x+rng.uniform(-.65,.65),y+rng.uniform(-.65,.65)
            lift = lobe*.105*h if columnar else .22*h*sin(lobe*2.4)
            verts=[]
            for ring,(radius,dz) in enumerate(((.22,.6),(.88,.77),(.82,.96),(.25,1.07))):
                for k in range(8):
                    angle=k*pi/4+ring*.18
                    r=spread*radius*rng.uniform(.77,1.22)
                    verts.append((xx+r*cos(angle),yy+r*sin(angle),z+lift+h*dz+rng.uniform(-.09,.09)))
            faces=[(r*8+k,r*8+(k+1)%8,(r+1)*8+(k+1)%8,(r+1)*8+k)
                   for r in range(3) for k in range(8)]
            surface('Pine' if lobe<3 else 'Olive',verts,faces+[tuple(range(24,32))])
    for name,(points,faces) in batches.items():
        key=name if name.endswith('_light') else f'{name}{tier}'
        asset.mesh(f'/Asset/Town_{tier}_{name}',points,faces,key)
