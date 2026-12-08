from types import SimpleNamespace

import numpy as np
import pytest

from green_city.green_city_77_neighborhood import assign_residents
from green_locomotion.courier_quay import quay_assignments, reset_quay, write_quay_deck


def courier(seed):
    return next(order for order in assign_residents(seed) if order.running)


def test_quay_routes_keep_city_coordinates_and_per_row_seed():
    seed = 2**32 - 1
    origins = np.array([[0., 0., 0.], [69., -69., 0.]])
    orders = quay_assignments(seed, origins)

    assert orders[0] == courier(seed)
    other = courier(0)
    assert orders[1].depart_at == other.depart_at
    assert orders[1].start_offset == other.start_offset
    assert orders[1].route.checkpoints == other.route.checkpoints
    np.testing.assert_allclose(orders[1].start_xy, np.array(other.start_xy) + origins[1, :2])
    np.testing.assert_allclose(orders[1].route.coordinates(orders[1].start_xy),
                               other.route.coordinates(other.start_xy))


def test_quay_indexed_reset_reuses_city_reset_and_preserves_other_rows(monkeypatch):
    import green_city.run_green_city_77_ as city

    seed = 1739
    origins = np.array([[0., 0., 0.], [69., 0., 0.], [0., -69., 0.]])
    env_origins = SimpleNamespace(cpu=lambda: SimpleNamespace(numpy=lambda: origins))
    env = SimpleNamespace(scene=SimpleNamespace(env_origins=env_origins), poses=np.full((3, 3), -1.))

    def fake_reset_fleet(actual, env_ids, starts):
        assert actual is env
        actual.poses[env_ids] = np.array(starts)[env_ids]

    monkeypatch.setattr(city, 'reset_fleet', fake_reset_fleet)
    reset_quay(env, [2, 0], seed)

    translated = np.add(courier(seed + 2).start_xy, origins[2, :2])
    np.testing.assert_allclose(env.poses[0], (*courier(seed).start_xy, 0.))
    np.testing.assert_allclose(env.poses[2], (*translated, 0.))
    np.testing.assert_array_equal(env.poses[1], -1.)


def test_quay_usd_contains_the_city_collision_box_and_physics_material(tmp_path):
    pytest.importorskip('pxr')
    from pxr import Usd, UsdPhysics

    stage = Usd.Stage.Open(str(write_quay_deck(tmp_path / 'quay.usda')))
    collider = stage.GetPrimAtPath('/Asset/Collision/Deck')
    assert collider.GetTypeName() == 'Cube' and collider.HasAPI(UsdPhysics.CollisionAPI)
    assert collider.GetAttribute('size').Get() == 1.
    np.testing.assert_allclose(collider.GetAttribute('xformOp:translate').Get(), [-30.5, -.35, -.12])
    np.testing.assert_allclose(collider.GetAttribute('xformOp:scale').Get(), [67., 26.2, .24])
    target, = collider.GetRelationship('material:binding:physics').GetTargets()
    material = UsdPhysics.MaterialAPI(stage.GetPrimAtPath(target))
    assert material.GetStaticFrictionAttr().Get() == pytest.approx(.88)
    assert material.GetDynamicFrictionAttr().Get() == pytest.approx(.88)
