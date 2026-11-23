from pathlib import Path

import pytest


def test_art_and_physical_deck_compose_with_resolved_textures(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Usd, UsdGeom, UsdPhysics
    from green_city.assets.darsena import write_district

    stage = Usd.Stage.Open(str(write_district(tmp_path/'darsena.usda')))
    assert stage.GetDefaultPrim().GetPath().pathString == '/Asset'
    assert UsdGeom.GetStageMetersPerUnit(stage) == 1.
    deck = stage.GetPrimAtPath('/Asset/Collision/Deck')
    assert deck.HasAPI(UsdPhysics.CollisionAPI)
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['guide']).ComputeWorldBound(deck).ComputeAlignedBox()
    assert bounds.GetMax()[2] == pytest.approx(0., abs=1e-6)
    assert not any(prim.HasAPI(UsdPhysics.RigidBodyAPI) for prim in stage.Traverse())
    textures = [prim.GetAttribute('inputs:file').Get() for prim in stage.Traverse()
                if prim.HasAttribute('inputs:file')]
    assert len(textures) >= 15
    assert all(texture.resolvedPath and Path(texture.resolvedPath).is_file() for texture in textures)
