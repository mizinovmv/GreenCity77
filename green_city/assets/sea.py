"""World-space swell with a shallow littoral band and broken foam streaks."""
from math import cos, exp, sin, sqrt
from random import Random

from pxr import Sdf, UsdGeom, UsdShade

from .geometry import PALETTE


def swell(x,y):
    return -.19+.043*sin(y*.96+x*.32+1.7*sin(x*.14))+.023*sin(x*.82-y*.51)+.012*cos(y*2.13+x*.07+sin(y*.14))


def sea(asset):
    rng = Random(407)
    points,faces,normals,colors,uv = [],[],[],[],[]
    for j in range(135):
        y=12.59+j*.58+j*j*.006
        for i in range(275):
            x=(i-137)*1.68
            # Stretch only the peripheral rings to the optical horizon.
            x += (1 if x>0 else -1)*max(0,abs(i-137)-120)**3*1.8
            far = max(0,j-117)
            yy = y+far**3*1.8
            z=swell(x,yy)
            points.append((x,yy,z))
            dx=(swell(x-.04,y)-swell(x+.04,y))/.08
            dy=(swell(x,y-.04)-swell(x,y+.04))/.08
            length=sqrt(1+dx*dx+dy*dy)
            normals.append((dx/length,dy/length,1/length))
            shallow=exp(-abs(y-15)*.078)
            shadow=1-.55*exp(-abs(y-52)*.57)*exp(-((x+30)/28)**4)
            colors.append(tuple(v*shadow for v in (.018+.016*shallow,.072+.095*shallow,.098+.057*shallow)))
            uv.append((x*.004+.002*sin(y*.2),y*.004+.002*cos(x*.17)))
            k=len(points)-1
            if i and j:
                faces.append((k-276,k-275,k,k-1))
    mesh=UsdGeom.Mesh(asset.mesh('/Asset/Sea',points,faces,'water'))
    mesh.CreateNormalsAttr(normals)
    mesh.SetNormalsInterpolation('vertex')
    mesh.CreateDisplayColorPrimvar('vertex').Set(colors)
    UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,'vertex').Set(uv)
    surface=UsdShade.Shader(asset.stage.GetPrimAtPath('/Asset/Materials/water/Surface'))
    reader=UsdShade.Shader.Define(asset.stage,'/Asset/Materials/water/Depth')
    reader.CreateIdAttr('UsdPrimvarReader_float3')
    reader.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('displayColor')
    surface.GetInput('diffuseColor').ConnectToSource(reader.CreateOutput('result',Sdf.ValueTypeNames.Float3))
    PALETTE['spindrift']=((.29,.39,.38),.43,0)
    points,faces=[],[]
    for i in range(240):
        x,y=rng.uniform(-60,2),52-rng.uniform(.1,2.6)
        k=len(points)
        for j in range(6):
            xx=x+j*.19
            yy=y+.075*sin(j*.6+i)
            for side in (-1,1):
                cy=yy+side*.026*sin(.15+j*.54)
                points.append((xx,cy,swell(xx,cy)+.024))
            if j:
                m=k+2*j
                faces.append((m-2,m,m+1,m-1))
    asset.mesh('/Asset/WharfFoam',points,faces,'spindrift')
