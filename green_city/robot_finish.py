"""Viewer-only finish for the moulded shells of the audited Green model."""
import numpy as np
from pxr import Sdf, Usd, UsdGeom, UsdShade, Vt

from .assets.finishes import save_map


def coating_maps(folder):
    """Periodic stipple with shallow rubbed areas and directional handling marks."""
    rng = np.random.default_rng(408)
    grain = rng.standard_normal((512,512))
    grain = (grain+np.roll(grain,1,0)+np.roll(grain,1,1))/3
    y,x = np.mgrid[:512,:512]*np.pi/256
    handling = np.clip(.63*np.sin(x+.46*np.cos(2*y))+.35*np.sin(2*y-x),0,1)
    traces = np.maximum(0,np.cos(18*y+2*x+np.sin(x)))**18 * handling**3
    tooling = np.sin(9*x+2*y+.4*np.cos(y))
    roughness = .42+.043*grain+.016*tooling-.105*handling-.044*traces
    save_map(folder/'green_shell_roughness.png',roughness)
    relief = grain*(.091-.043*handling)-.032*traces
    normal = np.stack((np.roll(relief,1,1)-relief,np.roll(relief,1,0)-relief,
                       np.ones_like(relief)),axis=-1)
    normal /= np.linalg.norm(normal,axis=-1,keepdims=True)
    save_map(folder/'green_shell_normal.png',.5+.5*normal)


def metric_uvs(mesh):
    # Project each triangle along its dominant normal. Link meshes have no UVs.
    points=np.asarray(mesh.GetPointsAttr().Get())
    counts=np.asarray(mesh.GetFaceVertexCountsAttr().Get())
    vertices=points[np.asarray(mesh.GetFaceVertexIndicesAttr().Get())]
    starts=np.cumsum(counts)-counts
    normals=np.cross(vertices[starts+1]-vertices[starts],vertices[starts+2]-vertices[starts])
    axis=np.repeat(np.abs(normals).argmax(axis=1),counts)
    rows=np.arange(len(vertices))
    uv=np.column_stack((vertices[rows,(axis+1)%3],vertices[rows,(axis+2)%3]))/.18
    UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st',Sdf.ValueTypeNames.TexCoord2fArray,
        UsdGeom.Tokens.faceVarying).Set(Vt.Vec2fArray.FromNumpy(uv.astype('float32')))


def dress_shells(robot, folder):
    stage=robot.GetStage()
    surfaces=('torso_yaw_link','neck_pitch_link','pelvis_link','forearm_link',
              'shoulder_roll_link','knee_pitch_link','_link_covers')
    # Select only visible bound panels, before expanding their instance roots.
    paths=[]
    for prim in Usd.PrimRange(robot,Usd.TraverseInstanceProxies()):
        if prim.IsA(UsdGeom.Mesh) and prim.GetName().endswith(surfaces):
            material=UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial()[0]
            if material and prim.GetParent().IsInstance():
                paths.append((prim.GetPath(),material.GetPath()))
    types=Sdf.ValueTypeNames
    for path,material in paths:
        stage.GetPrimAtPath(path.GetParentPath()).SetInstanceable(False)
        metric_uvs(UsdGeom.Mesh.Get(stage,path))
        for prefix in material.GetPrefixes():
            if prefix.HasPrefix(path.GetParentPath()) and stage.GetPrimAtPath(prefix).IsInstance():
                stage.GetPrimAtPath(prefix).SetInstanceable(False)
        surface=UsdShade.Shader.Get(stage,material.AppendChild('PreviewSurface'))
        uv=UsdShade.Shader.Define(stage,material.AppendChild('CoatingUV'))
        uv.CreateIdAttr('UsdPrimvarReader_float2')
        uv.CreateInput('varname',types.Token).Set('st')
        for channel,output,typ in (('roughness','r',types.Float),('normal','rgb',types.Normal3f)):
            tex=UsdShade.Shader.Define(stage,material.AppendChild('Shell_'+channel))
            tex.CreateIdAttr('UsdUVTexture')
            tex.CreateInput('file',types.Asset).Set(str(folder/f'green_shell_{channel}.png'))
            for wrap in ('wrapS','wrapT'):
                tex.CreateInput(wrap,types.Token).Set('repeat')
            tex.CreateInput('sourceColorSpace',types.Token).Set('raw')
            tex.CreateInput('st',types.Float2).ConnectToSource(uv.CreateOutput('result',types.Float2))
            if channel=='normal':
                tex.CreateInput('scale',types.Float4).Set((2,2,2,1))
                tex.CreateInput('bias',types.Float4).Set((-1,-1,-1,0))
            surface.CreateInput(channel,typ).ConnectToSource(tex.CreateOutput(output,
                types.Float if channel=='roughness' else types.Float3))
    return len(paths)
