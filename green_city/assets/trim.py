"""Original bands of glazed ceramic and limewash with salt deposits."""
from pxr import Sdf, UsdGeom, UsdShade


def frieze(asset, floor, style, z):
    stage = asset.stage
    matpath = '/Asset/Materials/QuayTrim'
    material = UsdShade.Material.Get(stage,matpath)
    if not material:
        material = UsdShade.Material.Define(stage,matpath)
        uv = UsdShade.Shader.Define(stage,matpath+'/UV')
        uv.CreateIdAttr('UsdPrimvarReader_float2')
        uv.CreateInput('varname',Sdf.ValueTypeNames.Token).Set('st')
        tex = UsdShade.Shader.Define(stage,matpath+'/Band')
        tex.CreateIdAttr('UsdUVTexture')
        tex.CreateInput('file',Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath('./maps/quay_trim.png'))
        tex.CreateInput('st',Sdf.ValueTypeNames.Float2).ConnectToSource(uv.CreateOutput('result',Sdf.ValueTypeNames.Float2))
        tex.CreateInput('wrapS',Sdf.ValueTypeNames.Token).Set('repeat')
        tex.CreateInput('sourceColorSpace',Sdf.ValueTypeNames.Token).Set('sRGB')
        shader = UsdShade.Shader.Define(stage,matpath+'/Surface')
        shader.CreateIdAttr('UsdPreviewSurface')
        shader.CreateInput('roughness',Sdf.ValueTypeNames.Float).Set(.46)
        shader.CreateInput('diffuseColor',Sdf.ValueTypeNames.Color3f).ConnectToSource(tex.CreateOutput('rgb',Sdf.ValueTypeNames.Float3))
        material.CreateSurfaceOutput().ConnectToSource(shader.CreateOutput('surface',Sdf.ValueTypeNames.Token))
    band = (style+floor)%3
    lo,hi = (band+.01)/3,(band+.99)/3
    mesh = UsdGeom.Mesh.Define(stage,f'/Asset/Frieze_{floor}')
    mesh.CreatePointsAttr([(-5,-4.632,z-.115),(5,-4.632,z-.115),(5,-4.632,z+.115),(-5,-4.632,z+.115)])
    mesh.CreateFaceVertexCountsAttr([4])
    mesh.CreateFaceVertexIndicesAttr([0,1,2,3])
    mesh.CreateSubdivisionSchemeAttr('none')
    UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,'vertex').Set([(0,lo),(5,lo),(5,hi),(0,hi)])
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material)
