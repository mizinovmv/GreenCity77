"""Windward cafe terraces, garlands and climbing plants."""
from math import sin,cos,pi
from random import Random
from pxr import UsdGeom
from .geometry import Asset


def terrace(root):
    asset=Asset(root/'terrace.usda',(4,2.8,3.2),'wood',0)
    for i in range(12):
        x = -1.98+i*.36
        panel = asset.box(f'/Asset/Canvas_{i}',(x,0,3),(.36,1.8,.07),'paint' if i%3==0 else 'teal')
        UsdGeom.Xformable(panel).AddRotateXOp().Set(-9.)
        asset.box(f'/Asset/Valance_{i}',(x,.89,2.83),(.36,.035,.24),'paint' if i%3==0 else 'teal')
    for i,x in enumerate((-1.94,1.94)):
        asset.beam(f'/Asset/Post_{i}',(x,.76,0),(x,.76,2.93),.028,'graphite')
    for i,x in enumerate((-1.,1.)):
        asset.cylinder(f'/Asset/Table_{i}',(x,.2,.76),.48,.055,'wood')
        asset.cylinder(f'/Asset/Pedestal_{i}',(x,.2,.38),.055,.74,'teal')
        for j in range(2):
            y = .2+(.72 if j else -.72)
            path = f'/Asset/Chair_{i}_{j}'
            asset.cylinder(path+'/Seat',(x,y,.44),.235,.06,'wood')
            for k in range(4):
                dx=.16*cos(pi*(k+.5)/2)
                dy=.16*sin(pi*(k+.5)/2)
                asset.beam(path+f'/Foot_{k}',(x+dx*1.3,y+dy*1.3,0),(x+dx,y+dy,.44),.018,'graphite')
            asset.box(path+'/Back',(x,y+(.22 if j else -.22),.64),(.40,.036,.39),'teal')
    rng=Random(40)
    points,faces=[],[]
    for vine in range(23):
        x=rng.uniform(-2.1,2.1)
        n=rng.randint(5,17)
        for k in range(n):
            z=2.91-k*.052
            xx=x+.075*sin(vine+k*.6)
            dx=(-1)**k*rng.uniform(.04,.09)
            idx=len(points)
            points.extend([(xx,.94,z),(xx+dx,.99,z+.02),(xx+dx*1.7,1.01,z-.065),(xx+dx*.6,.96,z-.03)])
            faces.append((idx,idx+1,idx+2,idx+3))
    leaves=asset.mesh('/Asset/Vines',points,faces,'leaf')
    UsdGeom.Mesh(leaves).CreateDoubleSidedAttr(True)
    asset.save()
