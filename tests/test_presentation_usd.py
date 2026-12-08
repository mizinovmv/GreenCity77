"""Run in the pinned runtime; host-only suites skip the OpenUSD integration."""
import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec('pxr'), 'Pinned OpenUSD runtime required')
class BackgroundTests(unittest.TestCase):
    def test_nested_neutral_physics_disabled_without_deleting_mesh(self):
        from pxr import Usd, UsdGeom, UsdPhysics
        from green_presentation.background import disable_physics
        stage = Usd.Stage.CreateInMemory()
        root = UsdGeom.Xform.Define(stage, '/Background').GetPrim()
        body = UsdGeom.Xform.Define(stage, '/Background/Body').GetPrim()
        UsdPhysics.RigidBodyAPI.Apply(body)
        UsdPhysics.ArticulationRootAPI.Apply(body)
        mesh = UsdGeom.Cube.Define(stage, '/Background/Body/Shape').GetPrim()
        UsdPhysics.CollisionAPI.Apply(mesh)
        joint = UsdPhysics.RevoluteJoint.Define(stage, '/Background/Hinge')
        disable_physics(root)
        self.assertFalse(UsdPhysics.RigidBodyAPI(body).GetRigidBodyEnabledAttr().Get())
        self.assertFalse(UsdPhysics.CollisionAPI(mesh).GetCollisionEnabledAttr().Get())
        self.assertFalse(joint.GetJointEnabledAttr().Get())
        self.assertFalse(body.HasAPI(UsdPhysics.ArticulationRootAPI))
        self.assertTrue(mesh.IsA(UsdGeom.Cube))


if __name__ == '__main__':
    unittest.main()
