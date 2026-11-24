"""Session-layer shell finish and neon visor for the audited Green head."""

from pathlib import Path

import numpy as np

HEAD = 'Geometry/root/pelvis_link/torso_yaw_link/neck_yaw_link/neck_pitch_link'
SHELL = 'neck_pitch_link'
SHELL_FINISH = ((.028, .032, .039), .36, .23)
VISOR_FINISH = ((.007, .011, .017), .255, .30)
WAVE_EMISSION = (.066, 1.18, .034)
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
    shell_color, shell_roughness, shell_metallic = SHELL_FINISH
    visor_color, visor_roughness, visor_metallic = VISOR_FINISH
    color = shell[:, None] * shell_color + visor[:, None] * visor_color
    roughness = shell_roughness * shell + visor_roughness * visor
    metallic = shell_metallic * shell + visor_metallic * visor
    return color, roughness, metallic


def smooth_shell_normals(points, triangles):
    """Weight the native shell normals by each triangle's angle at the vertex."""
    corners = points[triangles]
    edges = np.roll(corners, -1, axis=1) - corners
    face_normals = np.cross(edges[:, 0], -edges[:, 2])
    double_areas = np.linalg.norm(face_normals, axis=1, keepdims=True)
    directions = np.divide(face_normals, double_areas, out=np.zeros_like(face_normals),
                           where=double_areas > 0)
    corner_dots = -np.sum(edges * np.roll(edges, 1, axis=1), axis=-1)
    angles = np.arctan2(double_areas, corner_dots)
    normals = np.zeros_like(points)
    np.add.at(normals, triangles.ravel(), (directions[:, None, :] * angles[:, :, None]).reshape(-1, 3))
    lengths = np.linalg.norm(normals, axis=1, keepdims=True)
    return np.divide(normals, lengths, out=normals, where=lengths > 0)


def define_visor(stage, path):
    from pxr import Sdf, UsdGeom, Vt

    # Fit one curved cover over both stereo apertures in the neck-pitch frame.
    # The head faces +X, with native camera mounts at Y = +/-47 mm and Z = 159 mm.
    u, v = np.meshgrid(np.linspace(-1., 1., 81, dtype=np.float32),
                       np.linspace(-1., 1., 31, dtype=np.float32))
    # Span the aperture rims and roll the ends into the forehead and chin.
    height = .162 + .010 * u**2 + .067 * (1. - .40 * u**2) * v
    depth = .1355 - .018 * u**4 - .045 * u**8 - 4.8 * (height - .158)**2
    depth -= (.012 + .004 * u**2) * v**6
    points = np.stack((depth, .070 * u * (1. - .05 * v**2), height), axis=-1)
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
    normals = smooth_shell_normals(points, triangles)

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
        for name, (color, roughness, metallic), clearcoat, coat_roughness in (
            ('Shell', SHELL_FINISH, .35, .24),
            ('Visor', VISOR_FINISH, .52, .19),
        ):
            path = f'/World/GreenHeadFinishes/{name}'
            material = UsdShade.Material.Define(stage, path)
            shader = UsdShade.Shader.Define(stage, path + '/Surface')
            shader.CreateIdAttr('UsdPreviewSurface')
            shader.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(color)
            for key, value in (('roughness', roughness), ('metallic', metallic),
                               ('clearcoat', clearcoat), ('clearcoatRoughness', coat_roughness)):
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
