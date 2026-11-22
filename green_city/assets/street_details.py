"""Hand-placed uses of the curb and shop service frontage."""
from math import sin

from .geometry import PALETTE


def street_details(asset,rng):
    # The lowest point of each service cable is between facade anchor plates.
    for span,(y0,y1) in enumerate(((-19.,-7.4),(-7.4,3.2),(3.2,11.))):
        for wire in range(2):
            prev=None
            for j in range(13):
                t=j/12
                pos=(20.38+wire*.074,y0+(y1-y0)*t,6.7+wire*.10-.54*sin(3.14159*t))
                if prev:
                    asset.beam(f'/Asset/Service_{span}_{wire}_{j}',prev,pos,.014,'graphite')
                prev=pos
            asset.box(f'/Asset/Insulator_{span}_{wire}',pos,(.22,.12,.11),'paint')
    for i in range(3):
        x,y=20.1-.63*(i%2),-5.9
        z=.07+(i//2)*.39
        for k in range(4):
            xx=x+(.27 if k%2 else -.27)
            yy=y+(.19 if k//2 else -.19)
            asset.box(f'/Asset/Corner_{i}_{k}',(xx,yy,z+.18),(.044,.048,.37),'wood')
        for row in range(3):
            for side in (-1,1):
                asset.box(f'/Asset/SlatX_{i}_{row}_{side+1}',(x,y+side*.204,z+.068+.12*row),
                          (.59,.031,.096),'wood')
                asset.box(f'/Asset/SlatY_{i}_{row}_{side+1}',(x+side*.291,y,z+.068+.12*row),
                          (.031,.41,.096),'paint')
    for key,color in (('dry_leaf',(.28,.155,.047)),('paper',(.55,.50,.37))):
        PALETTE[key]=(color,.85,0.)
        points,faces=[],[]
        for _ in range(47 if key=='dry_leaf' else 8):
            x=rng.uniform(-5,21)
            y=rng.choice((-1,1))*(5.03+rng.random()**2*.67)
            size=rng.uniform(.035,.078)
            k=len(points)
            points.extend(((x-size,y,-.145),(x,y-size*.48,-.144),(x+size,y+.008,-.135),
                           (x+.008,y+size*.46,-.144),(x,y,-.125)))
            faces.extend(((k,k+1,k+4),(k+1,k+2,k+4),(k+2,k+3,k+4),(k+3,k,k+4)))
        asset.mesh('/Asset/Curb_'+key,points,faces,key)
