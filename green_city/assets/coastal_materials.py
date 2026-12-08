"""Photographic diffuse layers on metric, explicitly unwrapped coastal meshes."""
from pxr import Sdf, UsdGeom, UsdShade


def coastal_surface(asset, mesh, key, filename, coords, interpolation, gain):
    if not (asset.path.parent.parent/'surfaces'/filename).is_file():
        return
    types = Sdf.ValueTypeNames
    path = '/Asset/Materials/' + key
    shader = UsdShade.Shader.Get(asset.stage,path+'/Surface')
    reader = UsdShade.Shader.Define(asset.stage,path+'/UV')
    reader.CreateIdAttr('UsdPrimvarReader_float2')
    reader.CreateInput('varname',types.Token).Set('st')
    tex = UsdShade.Shader.Define(asset.stage,path+'/Diffuse')
    tex.CreateIdAttr('UsdUVTexture')
    tex.CreateInput('file',types.Asset).Set(Sdf.AssetPath('../surfaces/'+filename))
    tex.CreateInput('st',types.Float2).ConnectToSource(reader.CreateOutput('result',types.Float2))
    tex.CreateInput('sourceColorSpace',types.Token).Set('sRGB')
    tex.CreateInput('scale',types.Float4).Set((*gain,1))
    for axis in ('wrapS','wrapT'):
        tex.CreateInput(axis,types.Token).Set('repeat')
    shader.GetInput('diffuseColor').ConnectToSource(tex.CreateOutput('rgb',types.Float3))
    UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st',types.TexCoord2fArray,interpolation).Set(coords)
