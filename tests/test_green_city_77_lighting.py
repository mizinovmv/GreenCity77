from types import SimpleNamespace

import pytest


@pytest.mark.parametrize('previously_lit', [False, True])
def test_packaged_scene_keeps_both_showcase_lighting_presets(tmp_path, monkeypatch, previously_lit):
    pytest.importorskip('pxr')
    from PIL import Image
    from pxr import Ar, Sdf, Usd, UsdGeom, UsdLux, UsdUtils

    from green_city import lighting
    from green_city.green_city_77_cinematography import Shot
    from green_city.render_green_city_77_ import package_showcase_scene
    from green_city.showcase import light_showcase

    monkeypatch.setattr(lighting, 'green_city_77_haze', lambda _: None)
    Image.new('RGB', (8, 4), 'orange').save(tmp_path / 'sunset.jpg')
    Image.new('RGB', (8, 4), 'navy').save(tmp_path / 'twilight.jpg')
    take = SimpleNamespace(report={'coast': str(tmp_path)})
    stage = Usd.Stage.CreateInMemory()
    UsdGeom.Scope.Define(stage, '/World/green_city_77_')
    if previously_lit:
        light_showcase(stage, take, 'sunset')
    shot = Shot('port-arrival', 'sunset', .2, .2, .1, (-52., 32., 12.), (1., -1., 0.),
                (-42., -2., 5.), (1., 0., 0.), 29., 8.)
    path = tmp_path / 'GreenCity77.usdz'

    package_showcase_scene(stage, take, (shot,), path)

    packaged = Usd.Stage.Open(str(path))
    world = packaged.GetDefaultPrim()
    variants = world.GetVariantSets().GetVariantSet('lighting')
    assert variants.GetVariantNames() == ['Sunset', 'Twilight']
    assert variants.GetVariantSelection() == 'Sunset'
    camera = packaged.GetPrimAtPath('/World/ShowcaseCameras/port_arrival')
    sky = UsdLux.DomeLight.Get(packaged, '/World/Sky')
    sun = UsdLux.DistantLight.Get(packaged, '/World/Sun')
    fill = UsdLux.DistantLight.Get(packaged, '/World/ShowcaseLights/WaterfrontBounce')
    assert camera.GetCustomDataByKey('lightingPreset') == 'Sunset'
    for preset, color, intensity in (('Sunset', 'sunset', 1970.), ('Twilight', 'twilight', 430.)):
        assert variants.SetVariantSelection(preset)
        assert sun.GetIntensityAttr().Get() == intensity
        assert fill.GetPrim().GetAttribute('visibleInPrimaryRay').Get() is False
        texture = sky.GetTextureFileAttr().Get().resolvedPath
        assert Ar.IsPackageRelativePath(texture)
        outer, inner = Ar.SplitPackageRelativePathOuter(texture)
        assert outer == str(path) and inner.endswith(color + '.jpg')
        assert camera.GetAttribute('xformOp:transform').GetNumTimeSamples() == shot.frames
    assert bool(stage.GetPrimAtPath('/World/Sky')) is previously_lit
    _, _, missing = UsdUtils.ComputeAllDependencies(Sdf.AssetPath(str(path)))
    assert not missing
