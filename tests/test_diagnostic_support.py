"""Authoring guard for the diagnostic negative control, not product physics acceptance."""
import unittest

try:
    from pxr import PhysxSchema, Usd, UsdGeom, UsdPhysics, UsdShade
except ImportError:
    Usd = None


@unittest.skipIf(Usd is None, 'PhysX USD schema runtime required')
class DiagnosticSupportTests(unittest.TestCase):
    def test_replaces_only_selected_collider_and_preserves_body_and_material(self):
        from scripts.diagnose_wrench_contacts import replace_support
        stage = Usd.Stage.CreateInMemory()
        body = UsdGeom.Xform.Define(stage, '/bench')
        UsdPhysics.RigidBodyAPI.Apply(body.GetPrim())
        UsdPhysics.MassAPI.Apply(body.GetPrim()).CreateMassAttr(30.)
        material = UsdShade.Material.Define(stage, '/material')
        UsdPhysics.MaterialAPI.Apply(material.GetPrim()).CreateRestitutionAttr(.15)
        UsdShade.MaterialBindingAPI.Apply(body.GetPrim()).Bind(material, materialPurpose='physics')
        original = UsdGeom.Mesh.Define(stage, '/bench/mesh').GetPrim()
        other = UsdGeom.Cube.Define(stage, '/bench/other').GetPrim()
        for prim in [original, other]:
            UsdPhysics.CollisionAPI.Apply(prim)
        contact = PhysxSchema.PhysxCollisionAPI.Apply(original)
        contact.CreateContactOffsetAttr(.002)
        contact.CreateRestOffsetAttr(.001)
        before = {a.GetName(): a.Get() for a in body.GetPrim().GetAttributes()}
        flat = replace_support(stage, original, [[-.2, -.7, .668], [.2, -.7, .668],
                                                [.2, .7, .668], [-.2, .7, .668]], .66801)
        self.assertFalse(UsdPhysics.CollisionAPI(original).GetCollisionEnabledAttr().Get())
        self.assertTrue(UsdPhysics.CollisionAPI(other).GetCollisionEnabledAttr().Get())
        self.assertTrue(UsdPhysics.CollisionAPI(flat).GetCollisionEnabledAttr().Get())
        self.assertEqual(flat.GetParent(), body.GetPrim())
        self.assertEqual(UsdShade.MaterialBindingAPI(flat).ComputeBoundMaterial(materialPurpose='physics')[0].GetPath(), material.GetPath())
        self.assertEqual(PhysxSchema.PhysxCollisionAPI(flat).GetContactOffsetAttr().Get(), contact.GetContactOffsetAttr().Get())
        self.assertEqual(PhysxSchema.PhysxCollisionAPI(flat).GetRestOffsetAttr().Get(), contact.GetRestOffsetAttr().Get())
        self.assertEqual(before, {a.GetName(): a.Get() for a in body.GetPrim().GetAttributes()})
        bounds = UsdGeom.BBoxCache(0, ['default']).ComputeWorldBound(flat).ComputeAlignedRange()
        self.assertAlmostEqual(bounds.GetMax()[2], .66801)
        self.assertFalse(flat.HasAPI(UsdPhysics.RigidBodyAPI))
        self.assertFalse(flat.HasAPI(UsdPhysics.MassAPI))
