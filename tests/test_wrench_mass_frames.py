"""USD authoring regression; real dynamics is checked separately on mlrig."""
import unittest

try:
    from pxr import Gf, Usd, UsdGeom, UsdPhysics
except ImportError:
    Usd = None


@unittest.skipIf(Usd is None, 'OpenUSD runtime required')
class WrenchMassFrameTests(unittest.TestCase):
    def test_promotes_identical_explicit_mass_without_changing_source_or_joint(self):
        from scripts.factory_assets import author_wrench_mass_frames
        stage = Usd.Stage.CreateInMemory()
        UsdGeom.SetStageMetersPerUnit(stage, 1)
        UsdGeom.Xform.Define(stage, '/Asset')
        for name in ('jaw', 'knurl'):
            path = f'/Asset/Geometry/{name}_01_obj_00'
            body = UsdGeom.Xform.Define(stage, path)
            body.AddOrientOp().Set(Gf.Quatf(.9880068, 0, 0, .15441042))
            UsdPhysics.RigidBodyAPI.Apply(body.GetPrim())
            mesh = UsdGeom.Cube.Define(stage, path + '/shape')
            UsdPhysics.CollisionAPI.Apply(mesh.GetPrim())
            mass = UsdPhysics.MassAPI.Apply(mesh.GetPrim())
            mass.CreateMassAttr(.08)
            mass.CreateCenterOfMassAttr(Gf.Vec3f(.01, .02, .03))
            mass.CreateDiagonalInertiaAttr(Gf.Vec3f(2e-5, 3e-5, 4e-5))
            mass.CreatePrincipalAxesAttr(Gf.Quatf(.9880068, 0, 0, .15441042))
        joint = UsdPhysics.RevoluteJoint.Define(stage, '/Asset/joint')
        joint.CreateLowerLimitAttr(-12.)
        before = {str(p.GetPath()): {a.GetName(): a.Get() for a in p.GetAttributes()}
                  for p in stage.Traverse()}
        author_wrench_mass_frames(stage, '/Asset')
        for name in ('jaw', 'knurl'):
            body = stage.GetPrimAtPath(f'/Asset/Geometry/{name}_01_obj_00')
            self.assertTrue(body.HasAPI(UsdPhysics.MassAPI), 'Rigid body must own the explicit physical tensor')
            mesh = stage.GetPrimAtPath(str(body.GetPath()) + '/shape')
            for attr in ('physics:mass', 'physics:centerOfMass', 'physics:diagonalInertia', 'physics:principalAxes'):
                self.assertEqual(body.GetAttribute(attr).Get(), before[str(mesh.GetPath())][attr])
        for path, attrs in before.items():
            for name, value in attrs.items():
                self.assertEqual(stage.GetPrimAtPath(path).GetAttribute(name).Get(), value)

    def test_nonidentity_child_transform_is_rejected_before_any_write(self):
        from scripts.factory_assets import author_wrench_mass_frames
        stage = Usd.Stage.CreateInMemory()
        UsdGeom.SetStageMetersPerUnit(stage, 1)
        for name in ('jaw', 'knurl'):
            body = UsdGeom.Xform.Define(stage, f'/Asset/Geometry/{name}_01_obj_00')
            UsdPhysics.RigidBodyAPI.Apply(body.GetPrim())
            child = UsdGeom.Cube.Define(stage, str(body.GetPath()) + '/shape')
            UsdPhysics.CollisionAPI.Apply(child.GetPrim())
            mass = UsdPhysics.MassAPI.Apply(child.GetPrim())
            mass.CreateMassAttr(1.)
            mass.CreateCenterOfMassAttr(Gf.Vec3f(0))
            mass.CreateDiagonalInertiaAttr(Gf.Vec3f(2, 3, 4))
            mass.CreatePrincipalAxesAttr(Gf.Quatf(1))
            if name == 'knurl':
                child.AddTranslateOp().Set(Gf.Vec3d(.1, 0, 0))
        before = stage.GetRootLayer().ExportToString()
        with self.assertRaisesRegex(ValueError, 'identity'):
            author_wrench_mass_frames(stage, '/Asset')
        self.assertEqual(stage.GetRootLayer().ExportToString(), before)
