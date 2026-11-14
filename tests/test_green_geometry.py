"""Geometry seam tests; these do not establish simulator acceptance."""
import unittest
from green_task.observations import corners, maximum_speed


class GeometryTests(unittest.TestCase):
    def test_all_eight_corners_include_mixed_extrema(self):
        points = corners((-2, -1, 0), (2, 1, .1))
        rotated_y = [(x - y) / 2 ** .5 for x, y, _ in points]
        self.assertAlmostEqual(max(rotated_y), 3 / 2 ** .5)

    def test_independent_speed_maxima_include_articulated_knurl(self):
        self.assertEqual(maximum_speed([(4, 0, 0), (0, 0, 1)]), (4, 0, 0))
        self.assertEqual(maximum_speed([(0, 0, 1), (0, 9, 0)]), (0, 9, 0))
        with self.assertRaises(ValueError):
            maximum_speed([(float('nan'), 0, 0)])

    def test_native_usd_guide_and_inherited_scale(self):
        try:
            from pxr import Usd, UsdGeom, UsdPhysics
            import torch
        except ImportError:
            self.skipTest('USD/torch require the pinned rig runtime')
        from types import SimpleNamespace
        from green_task.observations import LiveGeometry, TOOL_PACKAGES
        stage = Usd.Stage.CreateInMemory()
        UsdGeom.SetStageMetersPerUnit(stage, 1.)
        UsdGeom.Xform.Define(stage, '/Tool').AddScaleOp().Set((2., 2., 2.))
        body = UsdGeom.Xform.Define(stage, '/Tool/body')
        body.AddScaleOp().Set((3., 3., 3.))
        UsdPhysics.RigidBodyAPI.Apply(body.GetPrim())
        UsdGeom.Cube.Define(stage, '/Tool/body/cube')
        UsdGeom.Xform.Define(stage, '/Tool/grasp').CreatePurposeAttr('guide')
        UsdGeom.BasisCurves.Define(stage, '/Tool/grasp/curve')
        hidden = UsdGeom.Cube.Define(stage, '/Tool/body/hidden')
        hidden.CreateSizeAttr(4.)
        hidden.CreatePurposeAttr('guide')
        hidden.CreateVisibilityAttr('invisible')
        UsdPhysics.CollisionAPI.Apply(hidden.GetPrim())
        env = SimpleNamespace(device='cpu', scene={p: SimpleNamespace(body_names=['body']) for p in TOOL_PACKAGES})
        geometry = LiveGeometry(env, stage, {p: '/Tool' for p in TOOL_PACKAGES})
        points = geometry.points['rubber_mallet'][0]
        self.assertTrue(torch.equal(points.amax(0), torch.tensor([12., 12., 12.])))
