"""Recessed facade inserts with original workshop and apartment textures."""
from math import cos, sin, pi
from pxr import Sdf, UsdGeom, UsdShade


def window(asset, path, corners, bay, upper):
    stage = asset.stage
    matpath = f'/Asset/Materials/Arcade_{int(upper)}_'+str((bay+int(upper))%4)
    mat = UsdShade.Material.Get(stage,matpath)
    if not mat:
        mat = UsdShade.Material.Define(stage,matpath)
        reader = UsdShade.Shader.Define(stage,matpath+'/UV')
        reader.CreateIdAttr('UsdPrimvarReader_float2')
        reader.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('st')
        tex = UsdShade.Shader.Define(stage,matpath+'/Print')
        tex.CreateIdAttr('UsdUVTexture')
        tex.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('../originals/arcade.png'))
        tex.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('sRGB')
        tex.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(reader.CreateOutput('result',Sdf.ValueTypeNames.Float2))
        rgb = tex.CreateOutput('rgb',Sdf.ValueTypeNames.Float3)
        shader = UsdShade.Shader.Define(stage,matpath+'/Surface')
        shader.CreateIdAttr('UsdPreviewSurface')
        shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).ConnectToSource(rgb)
        emission = UsdShade.Shader.Define(stage,matpath+'/Lamplight')
        emission.CreateIdAttr('UsdUVTexture')
        emission.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('./maps/lamplight.png'))
        emission.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('sRGB')
        emission.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(reader.GetOutput('result'))
        strength = (.16,.46,.9,.28)[(bay+int(upper))%4] if upper else 1.2
        emission.CreateInput('scale',Sdf.ValueTypeNames.Float4).Set((strength,strength,strength,1))
        shader.CreateInput('emissiveColor',Sdf.ValueTypeNames.Color3f).ConnectToSource(
            emission.CreateOutput('rgb',Sdf.ValueTypeNames.Float3))
        shader.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.32)
        mat.CreateSurfaceOutput().ConnectToSource(shader.CreateOutput('surface',Sdf.ValueTypeNames.Token))
    plane = UsdGeom.Mesh.Define(stage,path)
    plane.CreatePointsAttr(corners)
    plane.CreateFaceVertexIndicesAttr([0,1,2,3])
    plane.CreateFaceVertexCountsAttr([4])
    plane.CreateSubdivisionSchemeAttr('none')
    plane.CreateDoubleSidedAttr(True)
    u = bay%4/4
    v = .5 if upper else 0.
    coords = [(u,v),(u+.25,v),(u+.25,v+.5),(u,v+.5)]
    UsdGeom.PrimvarsAPI(plane).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,'vertex').Set(coords)
    UsdShade.MaterialBindingAPI.Apply(plane.GetPrim()).Bind(mat)


def entrance_windows(asset,layout):
    for idx,side in enumerate(('wall_north','wall_south')):
        x,y0,bottom,_,y1,top = layout['boxes'][side]
        x -= layout['start_xy'][0]+.085
        for floor,z in enumerate(((top+bottom)/2+.27,top+1.32,top+3.92)):
            for i in range(2):
                y = (y0+y1)/2 + (y1-y0)*(.26 if i else -.26)
                w = (y1-y0)*.195
                window(asset,f'/Asset/Shop_{idx}_{floor}_{i}',
                       [(x,y+w,z-.68),(x,y-w,z-.68),(x,y-w,z+.68),(x,y+w,z+.68)],
                       i+2*idx+floor, floor>0)

            if floor == 0:
                continue
            if idx==0:
                # Projecting glazed gallery of the waterfront boarding house.
                cy=(y0+y1)/2
                length=y1-y0-.30
                p=f'/Asset/Gallery_{floor}'
                asset.box(p+'/Apron',(x-.27,cy,z-.67),(.55,length,.31),'teal')
                asset.box(p+'/Kickplate',(x-.51,cy,z-.47),(.08,length,.23),'teal')
                for bay in range(6):
                    yy=cy-length/2+length*(bay+.5)/6
                    width=length/6-.07
                    center=x-.40
                    window(asset,p+f'/Room_{bay}',[(center,yy+width/2,z-.36),
                           (center,yy-width/2,z-.36),(center,yy-width/2,z+.64),
                           (center,yy+width/2,z+.64)],bay+floor,True)
                    if bay in (1,4):
                        asset.box(p+f'/Blind_{bay}',(x-.56,yy,z+.28),
                                  (.045,length/6-.05,.58),'wood')
                    asset.box(p+f'/Post_{bay}',(x-.57,yy-length/12,z+.07),
                              (.06,.045,1.27),'paint')
                asset.box(p+'/Drip',(x-.30,cy,z+.77),(.73,length+.20,.11),'teal')
                continue
            # Stone voussoirs frame the upper bays of the masonry wing.
            for i in range(2):
                y=(y0+y1)/2+(y1-y0)*(.26 if i else -.26)
                for j in range(11):
                    pts=[]
                    for depth in (.16,.025):
                        for radius,t in ((.84,j+.04),(.84,j+.96),(1.,j+.96),(1.,j+.04)):
                            angle=t*pi/11
                            pts.append((x-depth,y+radius*cos(angle),z+.27+.72*radius*sin(angle)))
                    asset.mesh(f'/Asset/Arch_{idx}_{floor}_{i}_{j}',pts,
                               [(0,1,2,3),(7,6,5,4),(0,4,5,1),(3,2,6,7),(1,5,6,2),(0,3,7,4)],
                               'paint' if j%4 else 'terrazzo')
                if (idx+floor+i)%3==0:
                    p=f'/Asset/Condenser_{idx}_{floor}_{i}'
                    asset.box(p+'/Case',(x-.22,y,z-.96),(.37,.84,.43),'paint')
                    for l in range(6):
                        asset.box(p+f'/Louver_{l}',(x-.42,y,z-1.11+.056*l),
                                  (.035,.68,.022),'graphite')
        for i in range(5):
            span=(y1-y0)/5
            yy=y0+(i+.5)*span
            asset.box(f'/Asset/Footing_{idx}_{i}',(x-.055,yy,bottom+.21),
                      (.19,span-.035,.42),'terrazzo')
        asset.cylinder(f'/Asset/Downpipe_{idx}',(x-.15,y0+.17,4.06),.059,8.,'graphite')
        for j in range(4):
            asset.cylinder(f'/Asset/Collar_{idx}_{j}',(x-.15,y0+.17,1.1+2*j),.071,.07,'steel')
        # Drip streaks and weathered canvas on alternating bays.
        for j in range(2):
            y=(y0+y1)/2+(y1-y0)*(.26 if j else -.26)
            if j==idx:
                for k in range(9):
                    cy=y+(k-4)*.205
                    pts=[(x-.08,cy-.103,2.94),(x-.08,cy+.103,2.94),
                         (x-.95,cy+.103,2.62),(x-.95,cy-.103,2.62),
                         (x-.95,cy+.103,2.49),(x-.95,cy-.103,2.49)]
                    panel=asset.mesh(f'/Asset/Sunshade_{idx}_{k}',pts,[(3,2,1,0),(3,5,4,2)],
                                     'wood' if k%3 else 'paint')
                    UsdGeom.Mesh(panel).CreateDoubleSidedAttr(True)
            for k in range(4):
                yy=y+.47+k*.042
                pts=[(x-.03,yy,5.81),(x-.03,yy+.024,5.81),
                     (x-.03,yy+.01,5.23+.11*(k%3))]
                mark=asset.mesh(f'/Asset/Runoff_{idx}_{j}_{k}',pts,[(0,1,2)],'wood')
                UsdGeom.Mesh(mark).CreateDoubleSidedAttr(True)
