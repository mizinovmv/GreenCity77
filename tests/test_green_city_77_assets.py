from pathlib import Path

import pytest


def test_art_and_physical_deck_compose_with_resolved_textures(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Usd, UsdGeom, UsdPhysics
    from green_city.assets.green_city_77_ import write_district

    stage = Usd.Stage.Open(str(write_district(tmp_path/'green_city_77_.usda')))
    assert stage.GetDefaultPrim().GetPath().pathString == '/Asset'
    assert UsdGeom.GetStageMetersPerUnit(stage) == 1.
    deck = stage.GetPrimAtPath('/Asset/Collision/Deck')
    assert deck.HasAPI(UsdPhysics.CollisionAPI)
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['guide']).ComputeWorldBound(deck).ComputeAlignedBox()
    assert bounds.GetMax()[2] == pytest.approx(0., abs=1e-6)
    assert not any(prim.HasAPI(UsdPhysics.RigidBodyAPI) for prim in stage.Traverse())
    signal = '/Asset/Signals/Cross_0_0'
    assert UsdGeom.Imageable.Get(stage, signal+'/Red/Lens_0').ComputeVisibility() == UsdGeom.Tokens.inherited
    assert UsdGeom.Imageable.Get(stage, signal+'/Green/Lens_0').ComputeVisibility() == UsdGeom.Tokens.invisible
    textures = [prim.GetAttribute('inputs:file').Get() for prim in stage.Traverse()
                if prim.HasAttribute('inputs:file')]
    assert len(textures) >= 15
    assert all(texture.resolvedPath and Path(texture.resolvedPath).is_file() for texture in textures)
    maps = {Path(texture.resolvedPath).name for texture in textures}
    assert {'art_marquee_nacre.png', 'art_marquee_marche.png', 'art_stallsign_0.png',
            'art_ferry.png', 'art_marina.png', 'art_quayposter_0.png',
            'art_clubboard.png', 'art_courtposter.png'} <= maps


def test_head_finish_overrides_only_the_instanced_head_visuals():
    pytest.importorskip('pxr')
    from pxr import Sdf, Usd, UsdGeom, UsdShade
    from green_city.green_head_finish import apply_green_head_finish, update_green_head_light, visor_light_color

    stage = Usd.Stage.CreateInMemory()
    original = UsdShade.Material.Define(stage, '/Original')
    source = UsdGeom.Xform.Define(stage, '/Source').GetPrim()
    mesh = UsdGeom.Mesh.Define(stage, '/Source/neck_pitch_link')
    mesh.CreatePointsAttr([(0., 0., 0.), (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)])
    mesh.CreateFaceVertexCountsAttr([3, 3])
    mesh.CreateFaceVertexIndicesAttr([0, 1, 2, 0, 3, 1])
    normal = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar(
        'normals', Sdf.ValueTypeNames.Normal3fArray, UsdGeom.Tokens.faceVarying)
    normal.Set([(0., 0., 1.), (0., 1., 0.)])
    normal.SetIndices([0, 0, 0, 1, 1, 1])
    UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(original)
    robot = '/World/Fleet/Green_0'
    head = robot + '/Geometry/root/pelvis_link/torso_yaw_link/neck_yaw_link/neck_pitch_link'
    shell = head + '/neck_pitch_link'
    left = head + '/left_head_camera'
    right = head + '/right_head_camera'
    collision = head + '/neck_pitch_link_1'
    for path in (shell, left, right, collision):
        instance = UsdGeom.Xform.Define(stage, path).GetPrim()
        instance.GetReferences().AddInternalReference(source.GetPath())
        instance.SetInstanceable(True)
    authored = stage.GetRootLayer().ExportToString()

    light = apply_green_head_finish(stage, [robot])
    update_green_head_light(stage, light, 1.)

    def bound(path):
        proxy = stage.GetPrimAtPath(path + '/neck_pitch_link')
        assert proxy.IsInstanceProxy()
        return UsdShade.MaterialBindingAPI(proxy).ComputeBoundMaterial()[0].GetPath().pathString

    assert bound(shell) == '/World/GreenHeadFinishes/Shell'
    assert bound(left) == bound(right) == '/World/GreenHeadFinishes/StereoHousing'
    assert bound(collision) == '/Original'
    mask = UsdShade.Shader.Get(stage, '/World/GreenHeadFinishes/Shell/LightMask')
    assert Path(mask.GetInput('file').Get().resolvedPath).is_file()
    assert tuple(light.Get()) == pytest.approx((*visor_light_color(1.), 1.))
    shell_mesh = UsdGeom.Mesh.Get(stage, shell + '/neck_pitch_link')
    smoothed = UsdGeom.PrimvarsAPI(shell_mesh).GetPrimvar('normals')
    assert smoothed.GetInterpolation() == UsdGeom.Tokens.vertex and not smoothed.IsIndexed()
    assert len(smoothed.Get()) == 4
    assert len(UsdGeom.PrimvarsAPI(shell_mesh).GetPrimvar('greenHeadColor').Get()) == 4
    assert len(UsdGeom.PrimvarsAPI(shell_mesh).GetPrimvar('greenHeadLightUv').Get()) == 4
    assert UsdShade.Shader.Get(stage, '/World/GreenHeadFinishes/Shell/Surface').GetInput('diffuseColor').HasConnectedSource()
    assert tuple(smoothed.Get()[0]) == pytest.approx((0., 2**-.5, 2**-.5))
    assert shell_mesh.GetPointsAttr().Get() == mesh.GetPointsAttr().Get()
    assert shell_mesh.GetFaceVertexIndicesAttr().Get() == mesh.GetFaceVertexIndicesAttr().Get()
    original_normals = UsdGeom.PrimvarsAPI.Get(stage, collision + '/neck_pitch_link').GetPrimvar('normals')
    assert original_normals.IsIndexed()
    assert stage.GetRootLayer().ExportToString() == authored


def test_head_finish_distinguishes_the_visor_trim_and_shell():
    import numpy as np
    from green_city.green_head_finish import shell_finish

    color, roughness, metallic, light_uv = shell_finish(np.asarray([
        (.11, 0., .16),  # Front, between the stereo cameras.
        (.11, 0., .226),  # Transition above the brow.
        (-.08, 0., .16),  # Back of the shell at eye height.
        (.09, 0., .25),  # Crown above the visor.
    ]))
    assert color[0, 1] < color[2, 1] < color[1, 1]
    assert color.max() < .1
    assert color[1, 1] > color[1, 0]
    assert color[2] == pytest.approx(color[3])
    assert roughness[0] < roughness[2]
    assert metallic[0] > metallic[2]
    assert light_uv[1, 1] == pytest.approx(.5)
    assert light_uv[2, 0] < 0.


def test_visor_light_cycles_through_three_colors_and_wraps_smoothly():
    from green_city.green_head_finish import visor_light_color

    teal, blue, jade = (visor_light_color(t) for t in (0., 1., 2.))
    assert teal[1] > teal[2] > teal[0]
    assert blue[2] > blue[1] > blue[0]
    assert jade[1] > jade[2] > jade[0] and jade[2] < teal[2]
    assert visor_light_color(.5) == pytest.approx(tuple((a + b) / 2 for a, b in zip(teal, blue)))
    assert visor_light_color(3.) == teal
    assert visor_light_color(2.999) == pytest.approx(teal, abs=.00001)
