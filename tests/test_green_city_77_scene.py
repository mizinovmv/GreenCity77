import pytest


def test_package_opens_with_the_recorded_scene_and_overview(tmp_path, monkeypatch):
    pytest.importorskip('pxr')
    from pxr import Usd, UsdGeom, UsdRender

    from green_city import render_green_city_77_ as render
    from green_city.green_city_77_cinematography import Shot

    monkeypatch.setattr(render, 'light_showcase', lambda *_: None)
    stage = Usd.Stage.CreateInMemory()
    stage.SetTimeCodesPerSecond(50.)
    stage.SetFramesPerSecond(50.)
    stage.SetStartTimeCode(0.)
    stage.SetEndTimeCode(20.)
    actor = UsdGeom.Xform.Define(stage, '/World/Fleet/Green_0')
    body = actor.AddTranslateOp(opSuffix='observed')
    body.Set((-21., 6., 1.), 1.)
    body.Set((-19., 6., 1.), 20.)
    ball = UsdGeom.Xform.Define(stage, '/World/Balls/Football').AddTranslateOp()
    ball.Set((-61., -1., .12), 1.)
    ball.Set((-59., -1., .12), 20.)
    signal = UsdGeom.Sphere.Define(stage, '/World/Signal/Green').CreateVisibilityAttr()
    signal.Set(UsdGeom.Tokens.invisible, 0.)
    signal.Set(UsdGeom.Tokens.inherited, 10.)
    UsdGeom.Camera.Define(stage, render.CAMERA)
    UsdGeom.Camera.Define(stage, '/OmniverseKit_Persp')
    shot = Shot('port-arrival', 'sunset', .2, .2, .1, (-52., 32., 12.), (1., -1., 0.),
                (-42., -2., 5.), (1., 0., 0.), 29., 8.)

    output = tmp_path / 'GreenCity77.usdz'
    render.package_showcase_scene(stage, None, (shot,), output)

    packaged = Usd.Stage.Open(str(output))
    overview = packaged.GetPrimAtPath('/World/ShowcaseCameras/port_arrival')
    settings = UsdRender.Settings.GetStageRenderSettings(packaged)
    assert settings and settings.GetCameraRel().GetTargets() == [overview.GetPath()]
    transform = UsdGeom.Xformable(overview).GetLocalTransformation()
    assert tuple(transform.ExtractTranslation()) == pytest.approx(shot.eye)
    perspective = UsdGeom.Camera.Get(packaged, '/OmniverseKit_Persp')
    assert perspective.GetLocalTransformation().ExtractTranslation() == transform.ExtractTranslation()
    assert not packaged.GetPrimAtPath(render.CAMERA)
    assert stage.GetPrimAtPath(render.CAMERA)
    assert not UsdRender.Settings.GetStageRenderSettings(stage)
    assert body.Get() is None
    assert ball.Get() is None
    assert signal.Get() == UsdGeom.Tokens.inherited
    assert packaged.GetTimeCodesPerSecond() == packaged.GetFramesPerSecond() == 50.
    assert packaged.GetEndTimeCode() == 20.
    for original in (body.GetAttr(), ball.GetAttr(), signal):
        exported = packaged.GetAttributeAtPath(original.GetPath())
        assert exported.Get() == original.Get(0.)
        assert exported.GetTimeSamples() == original.GetTimeSamples()
        assert [exported.Get(time) for time in original.GetTimeSamples()] == [
            original.Get(time) for time in original.GetTimeSamples()]
