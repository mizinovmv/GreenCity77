"""Recessed facade inserts with original workshop and apartment textures."""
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
