"""Session-layer shell finish and neon visor for the audited Green head."""

from pathlib import Path

import numpy as np

HEAD = 'Geometry/root/pelvis_link/torso_yaw_link/neck_yaw_link/neck_pitch_link'
SHELL = 'neck_pitch_link'
BLACK_SHELL = (.012, .014, .016)
BLACK_VISOR = (.005, .008, .012)
WAVE_EMISSION = (.024, 1.65, .013)
LIGHT_MASK = Path(__file__).resolve().parent / 'assets' / 'green_visor_mask.png'


def shell_finish(points):
    """Fit the dark finish to Green's native head coordinates."""
    x, y, z = points.T

    def smooth_mask(distance, width):
        t = np.clip(.5 + distance / width, 0., 1.)
        return t * t * (3. - 2. * t)

    sweep = (y / .074) ** 2
    brow_height = z - (.222 - .028 * sweep)
    chin = .068 + .040 * sweep
    face = smooth_mask(x - .055, .016) * smooth_mask(z - chin, .012)
    visor = face * smooth_mask(-brow_height, .009)
    shell = 1. - visor
    color = shell[:, None] * BLACK_SHELL + visor[:, None] * BLACK_VISOR
    roughness = .40 * shell + .22 * visor
    metallic = .22 * shell + .44 * visor
    return color, roughness, metallic


def define_visor(stage, path):
    from pxr import Sdf, UsdGeom, Vt

    # Fit one curved cover over both stereo apertures in the neck-pitch frame.
    # The head faces +X, with native camera mounts at Y = +/-47 mm and Z = 159 mm.
    u, v = np.meshgrid(np.linspace(-1., 1., 65, dtype=np.float32),
                       np.linspace(-1., 1., 21, dtype=np.float32))
    points = np.stack((.136 - .061 * u**6 - .014 * v**2,
                       .070 * u,
                       .163 + .041 * v * (1. - .46 * u**2)), axis=-1)
    normals = np.cross(np.gradient(points, axis=1), np.gradient(points, axis=0))
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    grid = np.arange(u.size, dtype=np.int32).reshape(u.shape)
    faces = np.stack((grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]), axis=-1).reshape(-1, 4)

    mesh = UsdGeom.Mesh.Define(stage, path)
    mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
    mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(points.reshape(-1, 3)))
    mesh.CreateFaceVertexCountsAttr(Vt.IntArray([4] * len(faces)))
    mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(faces.ravel()))
    mesh.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(normals.reshape(-1, 3)))
    mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
    uv = .5 + .5 * np.column_stack((u.ravel(), v.ravel()))
    st = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
    st.Set(Vt.Vec2fArray.FromNumpy(uv))
    return mesh.GetPrim()


def define_head_style(stage, visual, materials):
    from pxr import Sdf, UsdGeom, UsdShade, Vt

    mesh = UsdGeom.Mesh(visual.GetChild(SHELL))
    points = np.asarray(mesh.GetPointsAttr().Get())
    if not np.all(np.asarray(mesh.GetFaceVertexCountsAttr().Get()) == 3):
        raise ValueError('Expected the audited triangular Green head shell')
    triangles = np.asarray(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1, 3)
    a, b, c = points[triangles].transpose(1, 0, 2)
    face_normals = np.cross(b - a, c - a)
    normals = np.zeros_like(points)
    for corner in triangles.T:
        np.add.at(normals, corner, face_normals)
    length = np.linalg.norm(normals, axis=1, keepdims=True)
    np.divide(normals, length, out=normals, where=length > 0)

    # Inherit the native shell geometry and share the finish across Green instances.
    style = stage.CreateClassPrim('/GreenCitySmoothHead')
    mesh = UsdGeom.Mesh.Define(stage, style.GetPath().AppendChild(SHELL))
    api = UsdGeom.PrimvarsAPI(mesh)
    primvar = api.CreatePrimvar('normals', Sdf.ValueTypeNames.Normal3fArray, UsdGeom.Tokens.vertex)
    primvar.Set(Vt.Vec3fArray.FromNumpy(normals))
    primvar.BlockIndices()
    color, roughness, metallic = shell_finish(points)
    for name, kind, values in (
        ('greenHeadColor', Sdf.ValueTypeNames.Color3fArray, Vt.Vec3fArray.FromNumpy(color.astype(np.float32))),
        ('greenHeadRoughness', Sdf.ValueTypeNames.FloatArray, Vt.FloatArray.FromNumpy(roughness)),
        ('greenHeadMetallic', Sdf.ValueTypeNames.FloatArray, Vt.FloatArray.FromNumpy(metallic)),
    ):
        api.CreatePrimvar(name, kind, UsdGeom.Tokens.vertex).Set(values)
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(materials['Shell'], UsdShade.Tokens.strongerThanDescendants)
    visor = define_visor(stage, style.GetPath().AppendChild('Visor'))
    UsdShade.MaterialBindingAPI.Apply(visor).Bind(materials['Visor'])
    return style.GetPath()


def apply_green_head_finish(stage, robot_paths):
    from pxr import Sdf, Usd, UsdShade

    with Usd.EditContext(stage, stage.GetSessionLayer()):
        materials = {}
        for name, color, roughness, metallic, clearcoat in (
            ('Shell', BLACK_SHELL, .40, .22, .26),
            ('Visor', BLACK_VISOR, .22, .44, .26),
        ):
            path = f'/World/GreenHeadFinishes/{name}'
            material = UsdShade.Material.Define(stage, path)
            shader = UsdShade.Shader.Define(stage, path + '/Surface')
            shader.CreateIdAttr('UsdPreviewSurface')
            shader.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(color)
            for key, value in (('roughness', roughness), ('metallic', metallic),
                               ('clearcoat', clearcoat), ('clearcoatRoughness', .24)):
                shader.CreateInput(key, Sdf.ValueTypeNames.Float).Set(value)
            if name == 'Shell':
                for key, primvar, reader_type, kind in (
                    ('diffuseColor', 'greenHeadColor', 'float3', Sdf.ValueTypeNames.Float3),
                    ('roughness', 'greenHeadRoughness', 'float', Sdf.ValueTypeNames.Float),
                    ('metallic', 'greenHeadMetallic', 'float', Sdf.ValueTypeNames.Float),
                ):
                    reader = UsdShade.Shader.Define(stage, f'{path}/{primvar}')
                    reader.CreateIdAttr(f'UsdPrimvarReader_{reader_type}')
                    reader.CreateInput('varname', Sdf.ValueTypeNames.Token).Set(primvar)
                    surface_input = shader.GetInput(key)
                    reader.CreateInput('fallback', kind).Set(surface_input.Get())
                    surface_input.ConnectToSource(reader.CreateOutput('result', kind))
            else:
                uv = UsdShade.Shader.Define(stage, path + '/LightUv')
                uv.CreateIdAttr('UsdPrimvarReader_float2')
                uv.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('st')
                mask = UsdShade.Shader.Define(stage, path + '/LightMask')
                mask.CreateIdAttr('UsdUVTexture')
                mask.CreateInput('file', Sdf.ValueTypeNames.Asset).Set(Sdf.AssetPath(str(LIGHT_MASK)))
                for key, value in (('sourceColorSpace', 'raw'), ('wrapS', 'clamp'), ('wrapT', 'clamp')):
                    mask.CreateInput(key, Sdf.ValueTypeNames.Token).Set(value)
                mask.CreateInput('fallback', Sdf.ValueTypeNames.Float4).Set((0., 0., 0., 1.))
                mask.CreateInput('st', Sdf.ValueTypeNames.Float2).ConnectToSource(
                    uv.CreateOutput('result', Sdf.ValueTypeNames.Float2))
                shader.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(
                    mask.CreateOutput('rgb', Sdf.ValueTypeNames.Float3))
                mask.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set((*WAVE_EMISSION, 1.))
            material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), 'surface')
            materials[name] = material

        style = None
        for robot_path in robot_paths:
            head = Sdf.Path(robot_path).AppendPath(HEAD)
            for child in (SHELL, 'left_head_camera', 'right_head_camera'):
                path = head.AppendChild(child)
                visual = stage.GetPrimAtPath(path)
                if not visual or visual.IsInstanceProxy():
                    raise ValueError(f'Expected an editable Green head visual at {path}')
                if child == SHELL:
                    if style is None:
                        style = define_head_style(stage, visual, materials)
                    visual.GetInherits().AddInherit(style)
                else:
                    # These instance roots are the imported stereo housing visuals.
                    visual.SetActive(False)
