"""Session-layer finishes for the audited Green head and stereo camera housings."""

import numpy as np

HEAD = 'Geometry/root/pelvis_link/torso_yaw_link/neck_yaw_link/neck_pitch_link'
SHELL = 'neck_pitch_link'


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

    # One shared normal override for every shell instance. The native points and topology are inherited.
    style = stage.CreateClassPrim('/GreenCitySmoothHead')
    mesh = UsdGeom.Mesh.Define(stage, style.GetPath().AppendChild(SHELL))
    primvar = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
        'normals', Sdf.ValueTypeNames.Normal3fArray, UsdGeom.Tokens.vertex)
    primvar.Set(Vt.Vec3fArray.FromNumpy(normals))
    primvar.BlockIndices()
    return style.GetPath()


def apply_green_head_finish(stage, robot_paths):
    from pxr import Sdf, Usd, UsdShade

    with Usd.EditContext(stage, stage.GetSessionLayer()):
        materials = {}
        for name, color, roughness, metallic, clearcoat in (
            ('Shell', (.105, .17, .145), .35, .38, .32),
            ('StereoHousing', (.018, .034, .043), .22, .45, .24),
        ):
            path = f'/World/GreenHeadFinishes/{name}'
            material = UsdShade.Material.Define(stage, path)
            shader = UsdShade.Shader.Define(stage, path + '/Surface')
            shader.CreateIdAttr('UsdPreviewSurface')
            shader.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(color)
            for key, value in (('roughness', roughness), ('metallic', metallic),
                               ('clearcoat', clearcoat), ('clearcoatRoughness', .24)):
                shader.CreateInput(key, Sdf.ValueTypeNames.Float).Set(value)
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
