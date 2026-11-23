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
