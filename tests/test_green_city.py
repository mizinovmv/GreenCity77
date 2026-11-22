import copy
import unittest

from green_city import street_slice as city
from green_diagnostic import license_registry as lr



def evaluate():
    from green_city.run_slice import evaluate_checks
    return evaluate_checks


GOOD = dict(fallen=False, foot_contact_fraction=1., probe_force_n=49., probe_bottom_z=.1, door_angle_deg=30., cart_moved_m=1.)


class LayoutTest(unittest.TestCase):
    layout = city.load_layout()

    def changed(self, edit):
        layout = copy.deepcopy(self.layout)
        edit(layout)
        return city.validate_layout(layout)

    def test_slice_has_every_required_object_inside_30_by_30(self):
        self.assertEqual(city.validate_layout(self.layout), [])
        for name in (*city.REQUIRED_BOXES, *city.REQUIRED_OBJECTS):
            self.assertTrue(name in self.layout['boxes'] or name in self.layout)

    def test_invalid_geometry_is_refused(self):
        self.assertIn('route_gap', self.changed(lambda l: l['boxes']['curb'].__setitem__(0, 2.1)))
        self.assertIn('curb_height', self.changed(lambda l: l['boxes']['curb'].__setitem__(5, .2)))
        self.assertIn('outside_slice:plaza', self.changed(lambda l: l['boxes']['plaza'].__setitem__(3, 16)))
        self.assertIn('start_off_sidewalk', self.changed(lambda l: l.__setitem__('start_xy', [5, 0])))
        self.assertIn('route_blocked:cart', self.changed(lambda l: l['cart']['center'].__setitem__(1, 0.)))
        self.assertIn('missing:door', self.changed(lambda l: l.pop('door')))
        self.assertIn('profiles', self.changed(lambda l: l['profiles'].pop('detailed')))

    def test_obstacle_envelope_and_clearance_are_checked(self):
        def move_bench(layout):
            layout['dressing']['placements']['bench_west'][1] = [0., .77, 0.]

        self.assertIn('route_blocked:bench_west', self.changed(move_bench))
        self.assertIn('route_off_support', self.changed(lambda l: l['start_xy'].__setitem__(1, 4.9)))

    def test_every_spawned_asset_has_generator_provenance(self):
        from green_city.assets.pack import placements

        items = city.scene_inventory(self.layout)['items']
        self.assertEqual({item['id'] for item in items},
                         {name for name, _, _ in (*placements(self.layout), *placements(self.layout, distant=True))} | {'curb_probe'})
        self.assertTrue(all(item['generator'] and item['author'] for item in items))

    def test_all_profiles_share_one_placement(self):
        self.assertEqual(set(self.layout['profiles']), set(city.PROFILES))
        self.assertEqual({p['sim_profile'] for p in self.layout['profiles'].values()}, {'fast', 'balanced', 'reference'})

    def test_robot_starts_at_world_origin_on_the_sidewalk(self):
        x, y = self.layout['start_xy']
        self.assertEqual(city.world_center(self.layout, [x, y, 0.]), (0, 0, 0.))
        size, center = city.box_pose(self.layout, self.layout['boxes']['sidewalk'])
        self.assertAlmostEqual(center[2] + size[2] / 2, 0.)

    def test_inventory_is_original_but_needs_a_person_to_review_the_look(self):
        inventory = city.scene_inventory(self.layout)
        result = lr.check_scene(inventory, {}, 'internal-simulation')
        self.assertEqual(result.pop('visual_review'), ['visual_review_missing'])
        self.assertFalse(any(result.values()))

    def test_review_applies_only_to_the_reviewed_configuration(self):
        result = lr.check_scene(city.reviewed_inventory(self.layout), {}, 'internal-simulation')
        self.assertEqual(result.pop('visual_review'), ['visual_review_missing'])
        self.assertFalse(any(result.values()), result)
        stale = city.reviewed_inventory(self.layout, digest='0' * 64)
        self.assertEqual(lr.check_scene(stale, {}, 'internal-simulation')['visual_review'], ['visual_review_missing'])


class ChecksTest(unittest.TestCase):
    def test_control_run_is_fail_closed(self):
        check = evaluate()
        self.assertEqual(check(GOOD, .1), [])
        for change, reason in ((dict(fallen=True), 'robot_fell'), (dict(foot_contact_fraction=.5), 'no_pavement_contact'),
                               (dict(probe_force_n=0.), 'no_curb_contact'), (dict(probe_bottom_z=.2), 'no_curb_contact'),
                               (dict(door_angle_deg=1.), 'door_did_not_move'), (dict(cart_moved_m=0.), 'cart_did_not_move')):
            self.assertIn(reason, check({**GOOD, **change}, .1))


if __name__ == '__main__':
    unittest.main()


def test_surroundings_have_no_physics_and_route_is_supported(tmp_path):
    import pytest
    pytest.importorskip('pxr.Usd')
    from pxr import Usd, UsdPhysics
    from green_city.assets.pack import write_city_assets
    from green_city.assets.coast import write_surroundings

    layout = city.load_layout()
    write_city_assets(tmp_path, layout)
    write_surroundings(tmp_path, layout)
    stage = Usd.Stage.Open(str(tmp_path / 'surroundings.usda'))
    assert stage.GetPrimAtPath('/Asset/Palm_0/Trunk')
    assert stage.GetPrimAtPath('/Asset/EntryWing/Bay_0_0/Glass')
    import json
    inventory = json.loads((tmp_path/'scene_inventory.json').read_text())
    checks = lr.check_scene(inventory, {}, 'internal-simulation')
    assert checks.pop('visual_review') == ['visual_review_missing']
    assert {'material/asphalt','scenery/Cafe_0','map/tile_normal.png'} <= checks.keys()
    assert not any(checks.values())
    for prim in Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies()):
        assert not any('Physics' in api or 'Physx' in api for api in prim.GetAppliedSchemas()), prim
        assert not prim.IsA(UsdPhysics.Joint), prim
    from green_city.assets.pack import placements
    scene = Usd.Stage.CreateInMemory()
    for name,model,_ in placements(layout):
        scene.DefinePrim('/City/'+name).GetReferences().AddReference(str(tmp_path/(model+'.usda')))

    def counts():
        prims = list(Usd.PrimRange.Stage(scene, Usd.TraverseInstanceProxies()))
        return tuple(sum(p.HasAPI(schema) for p in prims)
                     for schema in (UsdPhysics.RigidBodyAPI, UsdPhysics.CollisionAPI))

    before = counts()
    assert min(before) > 0
    scene.DefinePrim('/Surroundings').GetReferences().AddReference(str(tmp_path/'surroundings.usda'))
    assert counts() == before
    for name in ('road', 'sidewalk', 'curb', 'plaza', 'stairs'):
        stage = Usd.Stage.Open(str(tmp_path / (name + '.usda')))
        paths = {p.GetName() for p in stage.Traverse() if p.HasAPI(UsdPhysics.CollisionAPI)}
        assert paths >= ({f'Step_{i}' for i in range(4)} if name == 'stairs' else {'Surface'})
