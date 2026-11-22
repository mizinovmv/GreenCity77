"""Slewing jib cranes and painted corrugated freight boxes."""
from math import cos, radians, sin

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .geometry import PALETTE


COATINGS = {'Vesari':(139,72,53),'Oltave':(70,99,100),'Tireno':(147,137,107)}


def coating_maps(folder, manifest):
    for i,(word,tint) in enumerate(COATINGS.items()):
        rng=np.random.default_rng(460+i)
        y,x=np.mgrid[:256,:720]
        seam=x%46
        tone=.90+.11*np.cos(seam*.14)-.18*np.exp(-((seam-17)/3)**2)
        pixels=np.array(tint)*tone[:,:,None]+rng.normal(0,2.8,(*x.shape,1))
        image=Image.fromarray(np.uint8(np.clip(pixels,0,255)))
        brush=ImageDraw.Draw(image)
        brush.text((37,43),word.upper(),font=ImageFont.load_default(size=52),fill=(211,204,178))
        brush.text((533,195),f'{27+i}   /   81',font=ImageFont.load_default(size=17),fill=(195,195,177))
        pixels=np.array(image,dtype=float)
        rust=np.zeros(x.shape)
        for _ in range(55):
            cx=rng.integers(720)
            cy=rng.choice([4,12,240,rng.integers(256)])
            run=y-cy
            rust+=np.exp(-abs(x-cx)/rng.uniform(.7,2.8)-abs(run)/rng.uniform(4,29))*(run>=0)
        alpha=np.minimum(.82,rust)[:,:,None]
        file=word+'_color.png'
        Image.fromarray(np.uint8(pixels*(1-alpha)+np.array((97,54,35))*alpha)).save(folder/file)
        manifest[file]=dict(purpose='painted freight box',recipe='original corrugation, lettering and rust')


def jib(a,x,y,n):
    path=f'/Asset/Gantry_{n}'
    tall=n==2
    z=8.4 if tall else 5.4
    a.cylinder(path+'/Foot',(x,y,1.47),2.15,.73,'dock_steel')
    a.cylinder(path+'/Pedestal',(x,y,(z+1.5)/2),1.1,z-1.5,'oxidized')
    a.cylinder(path+'/Bearing',(x,y,z),1.68,.43,'steel')
    a.box(path+'/Machinery',(x-1.33,y,z+.99),(4.4,2.92,1.78),'teal')
    a.box(path+'/Glazing',(x+1.05,y-1.3,z+1.43),(1.7,1.35,1.86),'glass')
    heading=radians(-28 if tall else 158)
    dx,dy=cos(heading),sin(heading)
    reach,rise=(8.1,11.2) if tall else (11.8,5.2)
    def point(t,side,upper=0):
        span=(.79-.46*t)*side
        return (x+dx*t*reach-dy*span,y+dy*t*reach+dx*span,z+1.2+t*rise+upper)
    for side in (-1,1):
        for upper in (0,1):
            a.beam(path+f'/Chord_{side+1}_{upper}',point(0,side,upper),point(1,side,upper),.105,'dock_steel')
        for j in range(8):
            a.beam(path+f'/Truss_{side+1}_{j}',point(j/8,side,j%2),point((j+1)/8,side,1-j%2),.075,'oxidized')
        apex=(x-dx*1.8,y-dy*1.8+side*.6,z+5.8)
        a.beam(path+f'/Kingpost_{side+1}',point(0,side),apex,.16,'dock_steel')
        a.beam(path+f'/Pendant_{side+1}',apex,point(.94,side,1),.046,'steel')
    end=point(1,0)
    a.beam(path+'/Hoist',end,(*end[:2],4.8),.039,'graphite')
    a.cylinder(path+'/Block',(*end[:2],4.67),.24,.36,'paint')
