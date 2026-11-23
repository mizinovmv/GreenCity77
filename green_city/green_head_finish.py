"""Session-layer finishes for the audited Green head and stereo camera housings."""

import numpy as np

HEAD = 'Geometry/root/pelvis_link/torso_yaw_link/neck_yaw_link/neck_pitch_link'
SHELL = 'neck_pitch_link'


def shell_finish(points):
    """Fit a ceramic shell, a dark faceplate and a teal reveal to Green's head."""
    x, y, z = points.T

    def smooth_mask(distance, width):
        t = np.clip(.5 + distance / width, 0., 1.)
        return t * t * (3. - 2. * t)

    sweep = (y / .074) ** 2
    brow = .222 - .028 * sweep
    chin = .068 + .040 * sweep
    face = smooth_mask(x - .055, .016) * smooth_mask(z - chin, .012)
    visor = face * smooth_mask(brow - z, .009)
    rim = face * smooth_mask(brow + .008 - z, .009) - visor
    porcelain = 1. - visor - rim
    color = (porcelain[:, None] * (.55, .64, .60)
             + visor[:, None] * (.010, .024, .033)
             + rim[:, None] * (.041, .29, .23))
    roughness = .37 * porcelain + .22 * visor + .30 * rim
    metallic = .13 * porcelain + .44 * visor + .28 * rim
    return color, roughness, metallic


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
    color, roughness, metallic = shell_finish(points)
    for name, kind, values in (
        ('greenHeadColor', Sdf.ValueTypeNames.Color3fArray, Vt.Vec3fArray.FromNumpy(color.astype(np.float32))),
        ('greenHeadRoughness', Sdf.ValueTypeNames.FloatArray, Vt.FloatArray.FromNumpy(roughness)),
        ('greenHeadMetallic', Sdf.ValueTypeNames.FloatArray, Vt.FloatArray.FromNumpy(metallic)),
    ):
        api.CreatePrimvar(name, kind, UsdGeom.Tokens.vertex).Set(values)
    return style.GetPath()


def apply_green_head_finish(stage, robot_paths):
    from pxr import Sdf, Usd, UsdShade

    with Usd.EditContext(stage, stage.GetSessionLayer()):
        materials = {}
        for name, color, roughness, metallic, clearcoat in (
            ('Shell', (.55, .64, .60), .37, .13, .38),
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
                # Bind at each visual's instance root so its shared mesh stays instanced.
                UsdShade.MaterialBindingAPI.Apply(visual).Bind(
                    materials[finish], UsdShade.Tokens.strongerThanDescendants)
