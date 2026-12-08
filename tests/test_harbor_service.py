from math import dist

import pytest


def test_harbor_service_composes_with_different_stage_clock(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Usd, UsdGeom, UsdLux, UsdPhysics, UsdShade

    from green_city.assets.coastal_motion import MOTION_SECONDS
    from green_city.assets.geometry import Asset
    from green_city.assets.harbor_service import WAKE_ROWS, harbor_service, position

    district = Asset(tmp_path / 'city' / 'coastal-district.usda', (70, 28, 3), 'district', 0.)
    district.stage.SetTimeCodesPerSecond(50.)
    harbor_service(district)
    stage = Usd.Stage.Open(str(district.save()))
    path = '/Asset/HarborService'
    ship = UsdGeom.Xform.Get(stage, path + '/Ferry')
    hull = UsdGeom.Mesh.Get(stage, path + '/Ferry/Hull/Starboard_1')
    window = UsdGeom.Mesh.Get(stage, path + '/Ferry/Cabin/StarboardWindow_3')
    lamp = UsdLux.SphereLight.Get(stage, path + '/Ferry/Cabin/CabinLamp_0')
    wake = UsdGeom.Mesh.Get(stage, path + '/Wake')
    assert ship and hull and window and lamp and wake
    assert len(hull.GetPointsAttr().Get()) == len(hull.GetNormalsAttr().Get())
    glass = UsdShade.MaterialBindingAPI(window).ComputeBoundMaterial()[0]
    surface = UsdShade.Shader.Get(stage, glass.GetPath().AppendChild('Surface'))
    assert 0. < surface.GetInput('opacity').Get() < .5
    texture = UsdShade.Shader.Get(stage, path + '/Materials/art_service_starboard/Ink')
    assert texture.GetInput('file').Get().resolvedPath
    painted = UsdShade.Shader.Get(stage, path + '/Materials/ferry_hull/Map_color')
    assert painted.GetInput('file').Get().resolvedPath
    opacity = UsdGeom.PrimvarsAPI(wake).GetPrimvar('foamOpacity').Get()
    assert len(opacity) == len(wake.GetPointsAttr().Get())
    assert all(a == 0. for a in opacity[::3]) and all(a == 0. for a in opacity[2::3])

    start, middle, end = (0., 21., float(MOTION_SECONDS))
    for time in (start, middle, end):
        frame = time * stage.GetTimeCodesPerSecond()
        transform = ship.GetLocalTransformation(frame)
        assert tuple(transform.ExtractTranslation())[:2] == pytest.approx(position(time)[:2])
        assert min(p[1] for p in wake.GetPointsAttr().Get(frame)) > 14.5
    assert wake.GetPointsAttr().GetTimeSamples()[-1] == end * stage.GetTimeCodesPerSecond()
    start_stern = ship.GetLocalTransformation(0.).Transform((-8.25, 0., 0.))
    origin = wake.GetPointsAttr().Get(0.)[WAKE_ROWS*3 + 1]
    assert dist(tuple(start_stern), tuple(origin)) < .7
    for prim in Usd.PrimRange(stage.GetPrimAtPath(path)):
        assert not prim.HasAPI(UsdPhysics.CollisionAPI)
        assert not prim.HasAPI(UsdPhysics.RigidBodyAPI)
