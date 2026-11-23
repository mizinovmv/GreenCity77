"""Session-layer finishes for the audited Green head and stereo camera housings."""

from pathlib import Path

import numpy as np

HEAD = 'Geometry/root/pelvis_link/torso_yaw_link/neck_yaw_link/neck_pitch_link'
SHELL = 'neck_pitch_link'
BLACK_SHELL = (.012, .014, .016)
TRIM = (.013, .032, .027)
LIGHT_PERIOD_S = 3.
LIGHT_COLORS = ((.009, .72, .59), (.035, .088, 1.05), (.037, .82, .078))
LIGHT_MASK = Path(__file__).resolve().parent / 'assets' / 'green_visor_mask.png'


def shell_finish(points):
    """Fit the black finish and light mask to Green's native head coordinates."""
    x, y, z = points.T

    def smooth_mask(distance, width):
        t = np.clip(.5 + distance / width, 0., 1.)
        return t * t * (3. - 2. * t)

    sweep = (y / .074) ** 2
    brow_height = z - (.222 - .028 * sweep)
    chin = .068 + .040 * sweep
    face = smooth_mask(x - .055, .016) * smooth_mask(z - chin, .012)
    visor = face * smooth_mask(-brow_height, .009)
    rim = face * smooth_mask(.008 - brow_height, .009) - visor
    shell = 1. - visor - rim
    color = (shell[:, None] * BLACK_SHELL
             + visor[:, None] * (.005, .008, .012)
             + rim[:, None] * TRIM)
    roughness = .40 * shell + .22 * visor + .30 * rim
    metallic = .22 * shell + .44 * visor + .28 * rim
    # The texture's centerline follows the visor brow. Its left edge fades out at the temples.
    light_uv = np.column_stack(((x - .047) / .021, .5 + (brow_height - .004) / .022))
    return color, roughness, metallic, light_uv


def visor_light_color(seconds):
    position = (seconds % LIGHT_PERIOD_S) / LIGHT_PERIOD_S * len(LIGHT_COLORS)
    index = int(position)
    blend = position - index
    blend = blend * blend * (3. - 2. * blend)
    return tuple(a + (b - a) * blend for a, b in zip(LIGHT_COLORS[index], LIGHT_COLORS[(index + 1) % len(LIGHT_COLORS)]))


def update_green_head_light(stage, light, seconds):
    from pxr import Usd

    with Usd.EditContext(stage, stage.GetSessionLayer()):
        light.Set((*visor_light_color(seconds), 1.))


def define_smooth_shell(stage, visual):
    from pxr import Sdf, UsdGeom, Vt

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

    # Instance the shared appearance and inherit all geometry from the native asset.
    style = stage.CreateClassPrim('/GreenCitySmoothHead')
    mesh = UsdGeom.Mesh.Define(stage, style.GetPath().AppendChild(SHELL))
    api = UsdGeom.PrimvarsAPI(mesh)
    primvar = api.CreatePrimvar('normals', Sdf.ValueTypeNames.Normal3fArray, UsdGeom.Tokens.vertex)
    primvar.Set(Vt.Vec3fArray.FromNumpy(normals))
    primvar.BlockIndices()
    color, roughness, metallic, light_uv = shell_finish(points)
    for name, kind, values in (
        ('greenHeadColor', Sdf.ValueTypeNames.Color3fArray, Vt.Vec3fArray.FromNumpy(color.astype(np.float32))),
        ('greenHeadRoughness', Sdf.ValueTypeNames.FloatArray, Vt.FloatArray.FromNumpy(roughness)),
        ('greenHeadMetallic', Sdf.ValueTypeNames.FloatArray, Vt.FloatArray.FromNumpy(metallic)),
        ('greenHeadLightUv', Sdf.ValueTypeNames.TexCoord2fArray, Vt.Vec2fArray.FromNumpy(light_uv)),
    ):
        api.CreatePrimvar(name, kind, UsdGeom.Tokens.vertex).Set(values)
    return style.GetPath()


def apply_green_head_finish(stage, robot_paths):
    from pxr import Sdf, Usd, UsdShade

    with Usd.EditContext(stage, stage.GetSessionLayer()):
        materials = {}
        for name, color, roughness, metallic, clearcoat in (
            ('Shell', BLACK_SHELL, .40, .22, .26),
            ('StereoHousing', (.011, .018, .023), .19, .40, .34),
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
                uv = UsdShade.Shader.Define(stage, path + '/LightUv')
                uv.CreateIdAttr('UsdPrimvarReader_float2')
                uv.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('greenHeadLightUv')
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
                light = mask.CreateInput('scale', Sdf.ValueTypeNames.Float4)
                light.Set((*visor_light_color(0.), 1.))
            material.CreateSurfaceOutput().ConnectToSource(shader.ConnectableAPI(), 'surface')
            materials[name] = material

        smooth_shell = None
        for robot_path in robot_paths:
            head = Sdf.Path(robot_path).AppendPath(HEAD)
            for child, finish in ((SHELL, 'Shell'), ('left_head_camera', 'StereoHousing'),
                                  ('right_head_camera', 'StereoHousing')):
                path = head.AppendChild(child)
                visual = stage.GetPrimAtPath(path)
                if not visual or visual.IsInstanceProxy():
                    raise ValueError(f'Expected an editable Green head visual at {path}')
                if child == SHELL:
                    if smooth_shell is None:
                        smooth_shell = define_smooth_shell(stage, visual)
                    visual.GetInherits().AddInherit(smooth_shell)
                # Bind at each visual's instance root so the native mesh stays instanced.
                UsdShade.MaterialBindingAPI.Apply(visual).Bind(
                    materials[finish], UsdShade.Tokens.strongerThanDescendants)
        return light
