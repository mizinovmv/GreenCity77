"""Session-layer optical aperture repair and wave finish for the audited Green head."""

from pathlib import Path

import numpy as np

HEAD = 'Geometry/root/pelvis_link/torso_yaw_link/neck_yaw_link/neck_pitch_link'
SHELL = 'neck_pitch_link'
STYLE_PATH = '/GreenCitySmoothHead'
SHELL_FINISH = ((.028, .032, .039), .36, .23)
WAVE_EMISSION = (.066, 1.18, .034)
LIGHT_MASK = Path(__file__).resolve().parent / 'assets' / 'green_visor_mask.png'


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


def repair_optical_recesses(points, triangles):
    """Rebuild the two optical recesses from the surrounding native face curvature."""
    # The imported STL can split vertices at normal or UV seams. Weld coincident
    # positions so the replacement skin shares its perimeter with the native mesh.
    points, indices = np.unique(points, axis=0, return_inverse=True)
    triangles = indices.reshape(-1)[triangles]
    eye_y, eye_z = .0317, .159
    radius = np.hypot(np.abs(points[:, 1]) - eye_y, points[:, 2] - eye_z)
    cut = ((radius < .023) & (points[:, 0] > .094))[triangles].any(axis=1)
    removed = triangles[cut]
    edges = removed[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    _, first, counts = np.unique(np.sort(edges, axis=1), axis=0,
                                 return_index=True, return_counts=True)
    boundary = edges[first[counts == 1]]
    rims = []
    for side in (-1, 1):
        center = np.array([side * eye_y, eye_z])
        # In the YZ projection the outward-facing skin runs counterclockwise.
        # The inner walls of the native recess run in the opposite direction.
        a, b = (points[column, 1:] - center for column in boundary.T)
        outward = a[:, 0] * b[:, 1] > a[:, 1] * b[:, 0]
        exterior = ((points[boundary, 0] > .100) & (radius[boundary] >= .023)
                    & (side * points[boundary, 1] > 0)).all(axis=1)
        successors = dict(boundary[outward & exterior])
        while successors:
            start = next(iter(successors))
            current, ring = start, []
            while current in successors:
                ring.append(current)
                current = successors.pop(current)
            if current == start and len(ring) >= 3:
                rims.append((center, np.array(ring)))
                break
        else:
            raise ValueError('Could not trace both exterior rims of the native Green head')

    def profile_basis(yz):
        # A symmetric cross-section and cubic vertical sweep follow the native
        # crown and cheeks. Scale coordinates for the least-squares fit.
        y = yz[:, 0] / .050
        z = (yz[:, 1] - eye_z) / .030
        return np.column_stack((np.ones_like(y), y**2, y**4, y**6, z, z**2,
                                z**3, y**2 * z, y**2 * z**2, y**4 * z))

    samples = points[np.concatenate([rim for _, rim in rims])]
    fit = np.linalg.lstsq(profile_basis(samples[:, 1:]), samples[:, 0], rcond=None)[0]
    vertices, faces = [points], [triangles[~cut]]
    offset = len(points)
    for center, rim in rims:
        yz = points[rim, 1:]
        residual = points[rim, 0] - profile_basis(yz) @ fit
        outer = rim
        for scale in np.arange(7, 0, -1) / 8:
            ring = center + scale * (yz - center)
            depth = profile_basis(ring) @ fit + scale**3 * residual
            vertices.append(np.column_stack((depth, ring)))
            inner = np.arange(offset, offset + len(rim))
            offset += len(rim)
            faces.extend((np.column_stack((outer, np.roll(outer, -1), inner)),
                          np.column_stack((np.roll(outer, -1), np.roll(inner, -1), inner))))
            outer = inner
        vertices.append(np.column_stack((profile_basis(center[None]) @ fit, center[None])))
        faces.append(np.column_stack((outer, np.roll(outer, -1), np.full(len(rim), offset))))
        offset += 1
    return np.vstack(vertices).astype(np.float32), np.vstack(faces).astype(np.int32)


def wave_uvs(points, triangles):
    """Project the mask across the front surface in the native neck-pitch frame."""
    corners = points[triangles]
    uv = np.empty((*triangles.shape, 2), dtype=np.float32)
    uv[..., 0] = .5 + corners[..., 1] / .136
    uv[..., 1] = .5 + (corners[..., 2] - .159) / .078
    uv[corners[..., 0].mean(axis=1) < .065] = 0.
    return uv.reshape(-1, 2)


def define_head_style(stage, visual, material):
    from pxr import Sdf, UsdGeom, UsdShade, Vt

    mesh = UsdGeom.Mesh(visual.GetChild(SHELL))
    points = np.asarray(mesh.GetPointsAttr().Get())
    if not np.all(np.asarray(mesh.GetFaceVertexCountsAttr().Get()) == 3):
        raise ValueError('Expected the audited triangular Green head shell')
    triangles = np.asarray(mesh.GetFaceVertexIndicesAttr().Get()).reshape(-1, 3)
    points, triangles = repair_optical_recesses(points, triangles)
    normals = smooth_shell_normals(points, triangles)

    # Share the repaired visual and its finish across Green instances.
    style = stage.CreateClassPrim(STYLE_PATH)
    mesh = UsdGeom.Mesh.Define(stage, style.GetPath().AppendChild(SHELL))
    mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(points))
    mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(triangles), 3, dtype=np.int32)))
    mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(triangles.ravel()))
    api = UsdGeom.PrimvarsAPI(mesh)
    primvar = api.CreatePrimvar('normals', Sdf.ValueTypeNames.Normal3fArray, UsdGeom.Tokens.vertex)
    primvar.Set(Vt.Vec3fArray.FromNumpy(normals))
    primvar.BlockIndices()
    uv = api.CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying)
    uv.Set(Vt.Vec2fArray.FromNumpy(wave_uvs(points, triangles)))
    uv.BlockIndices()
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(material, UsdShade.Tokens.strongerThanDescendants)
    return style


def apply_green_head_finish(stage, robot_paths):
    from pxr import Sdf, Usd, UsdShade

    with Usd.EditContext(stage, stage.GetSessionLayer()):
        path = '/World/GreenHeadFinishes/Shell'
        color, roughness, metallic = SHELL_FINISH
        material = UsdShade.Material.Define(stage, path)
        shader = UsdShade.Shader.Define(stage, path + '/Surface')
        shader.CreateIdAttr('UsdPreviewSurface')
        shader.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(color)
        for key, value in (('roughness', roughness), ('metallic', metallic),
                           ('clearcoat', .35), ('clearcoatRoughness', .24)):
            shader.CreateInput(key, Sdf.ValueTypeNames.Float).Set(value)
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

        style = stage.GetPrimAtPath(STYLE_PATH)
        for robot_path in robot_paths:
            head = Sdf.Path(robot_path).AppendPath(HEAD)
            for child in (SHELL, 'left_head_camera', 'right_head_camera'):
                path = head.AppendChild(child)
                visual = stage.GetPrimAtPath(path)
                if not visual or visual.IsInstanceProxy():
                    raise ValueError(f'Expected an editable Green head visual at {path}')
                if child == SHELL:
                    if not style:
                        style = define_head_style(stage, visual, material)
                    visual.GetInherits().AddInherit(style.GetPath())
                else:
                    # These instance roots are the imported stereo housing visuals.
                    visual.SetActive(False)
