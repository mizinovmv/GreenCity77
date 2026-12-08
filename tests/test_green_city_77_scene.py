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


@pytest.mark.parametrize(('previous', 'requested', 'expected_rgb', 'render_count'), [
    (82 / 30, 83 / 30, (255, 0, 138), 2),
    (83 / 30, 2.8, (0, 255, 140), 2),
    (2.8, 85 / 30, (0, 255, 142), 2),
    (85 / 30, 2.8, (0, 255, 140), 2),
    (2.8, 83 / 30, (255, 0, 138), 2),
    (85 / 30, 85 / 30, (0, 255, 142), 1),
])
def test_capture_uses_the_requested_pose_and_signal(previous, requested, expected_rgb, render_count, monkeypatch):
    pytest.importorskip('pxr')
    from types import SimpleNamespace

    import numpy as np
    from pxr import Usd, UsdGeom

    from green_city import render_green_city_77_ as render

    stage = Usd.Stage.CreateInMemory()
    stage.SetTimeCodesPerSecond(50.)
    signal = UsdGeom.Sphere.Define(stage, '/Signal').CreateVisibilityAttr()
    signal.Set(UsdGeom.Tokens.invisible, 0.)
    signal.Set(UsdGeom.Tokens.inherited, 140.)
    pose = UsdGeom.Xform.Define(stage, '/Actor').AddTranslateOp()
    pose.Set((0., 0., 0.), 0.)
    pose.Set((150., 0., 0.), 150.)
    monkeypatch.setattr(render, 'RESOLUTION', (1, 1))

    class Timeline:
        time = previous

        def get_current_time(self):
            return self.time

        def set_current_time(self, time):
            self.time = time

        def commit(self):
            self.time_code = self.time * self.get_time_codes_per_second()

        def get_time_codes_per_second(self):
            return stage.GetTimeCodesPerSecond()

    timeline = Timeline()
    timeline.commit()
    completed_times = []
    frame = np.full((1, 1, 4), 255, dtype=np.uint8)

    def scene_pixel():
        green = signal.Get(timeline.time_code) == UsdGeom.Tokens.inherited
        return (0 if green else 255, 255 if green else 0, round(pose.Get(timeline.time_code)[0]))

    pending = scene_pixel()

    def step(*, rt_subframes, pause_timeline, delta_time, wait_for_render):
        nonlocal pending
        assert rt_subframes == 1 and pause_timeline and delta_time == 0. and wait_for_render
        completed_times.append(timeline.get_current_time())
        frame[0, 0, :3] = pending
        pending = scene_pixel()

    rep = SimpleNamespace(orchestrator=SimpleNamespace(step=step))
    pixels = SimpleNamespace(get_data=lambda: frame)

    result = render.read_frame(rep, timeline, pixels, requested)

    assert tuple(result[0, 0, :3]) == expected_rgb
    assert completed_times == [requested] * render_count
