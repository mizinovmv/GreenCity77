"""Guard opt-in contact-law scope using real USD material resolution."""
import unittest

try:
    from pxr import PhysxSchema, Usd, UsdGeom, UsdPhysics, UsdShade
except ImportError:
    Usd = None


@unittest.skipIf(Usd is None, 'PhysX USD schema runtime required')
class SupportContactModelTests(unittest.TestCase):
    def test_shared_material_and_other_colliders_unchanged(self):
        from scenes.support_contact_model import apply_min_contact
        stage = Usd.Stage.CreateInMemory()
        UsdGeom.Xform.Define(stage, '/bench')
        material = UsdShade.Material.Define(stage, '/source')
        api = UsdPhysics.MaterialAPI.Apply(material.GetPrim())
        api.CreateStaticFrictionAttr(.5)
        api.CreateDynamicFrictionAttr(.4)
        api.CreateRestitutionAttr(.15)
        for path in ['/bench/top', '/bench/door', '/other']:
            prim = UsdGeom.Cube.Define(stage, path).GetPrim()
            UsdPhysics.CollisionAPI.Apply(prim)
            UsdPhysics.MassAPI.Apply(prim).CreateMassAttr(5.)
            UsdShade.MaterialBindingAPI.Apply(prim).Bind(material, materialPurpose='physics')
        def properties(prim):
            return ({a.GetName(): str(a.Get()) for a in prim.GetAttributes()},
                    {r.GetName(): list(r.GetTargets()) for r in prim.GetRelationships()
                     if r.GetName() != 'material:binding:physics'})
        preserved = {str(p.GetPath()): properties(p) for p in stage.Traverse()}
        before = stage.GetRootLayer().ExportToString()
        original = {a.GetName(): a.Get() for a in material.GetPrim().GetAttributes()}
        report = apply_min_contact(stage, '/bench', ['/top'])
        self.assertEqual(report[0]['source_material'], '/source')
        top = stage.GetPrimAtPath('/bench/top')
        selected = UsdShade.MaterialBindingAPI(top).ComputeBoundMaterial(materialPurpose='physics')[0]
        self.assertNotEqual(selected.GetPath(), material.GetPath())
        self.assertEqual(PhysxSchema.PhysxMaterialAPI(selected).GetFrictionCombineModeAttr().Get(), 'min')
        self.assertEqual(UsdPhysics.MaterialAPI(selected).GetStaticFrictionAttr().Get(), .5)
        self.assertAlmostEqual(UsdPhysics.MaterialAPI(selected).GetDynamicFrictionAttr().Get(), .4)
        self.assertAlmostEqual(UsdPhysics.MaterialAPI(selected).GetRestitutionAttr().Get(), .15)
        self.assertEqual(original, {a.GetName(): a.Get() for a in material.GetPrim().GetAttributes()})
        for path in ['/bench/door', '/other']:
            p = stage.GetPrimAtPath(path)
            self.assertEqual(UsdShade.MaterialBindingAPI(p).ComputeBoundMaterial(materialPurpose='physics')[0].GetPath(), material.GetPath())
            self.assertEqual(UsdPhysics.MassAPI(p).GetMassAttr().Get(), 5.)
        self.assertEqual(UsdPhysics.MassAPI(top).GetMassAttr().Get(), 5.)
        self.assertEqual(report[0]['source_material_users'], ['/bench/door', '/bench/top', '/other'])
        for path, values in preserved.items():
            self.assertEqual(properties(stage.GetPrimAtPath(path)), values, path)
        self.assertNotEqual(before, stage.GetRootLayer().ExportToString())

    def test_preflight_rejects_missing_collider_before_any_write(self):
        from scenes.support_contact_model import apply_min_contact
        stage = Usd.Stage.CreateInMemory()
        UsdGeom.Xform.Define(stage, '/bench')
        before = stage.GetRootLayer().ExportToString()
        with self.assertRaises(ValueError):
            apply_min_contact(stage, '/bench', ['/missing'])
        self.assertEqual(before, stage.GetRootLayer().ExportToString())
