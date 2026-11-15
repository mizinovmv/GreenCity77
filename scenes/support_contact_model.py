"""Opt-in friction mixing on named source support colliders, before physics creation."""
import json

COLLIDERS = {
    'workbench': ('/Geometry/table_01_obj_00/table_01_mesh_00',),
    'crate': ('/Geometry/sm_box_a01_obj_00/sm_box_a01_mesh_00',),
}


def apply_min_contact(stage, root, collider_paths):
    """Bind private referenced materials; retain shared source materials and coefficients."""
    from pxr import PhysxSchema, UsdPhysics, UsdShade
    pending = []
    # Validate every selected collider and pair mode before authoring anything.
    for suffix in collider_paths:
        prim = stage.GetPrimAtPath(root + suffix)
        if not prim or not prim.HasAPI(UsdPhysics.CollisionAPI):
            raise ValueError(f'Missing support collider: {root + suffix}')
        material, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial(materialPurpose='physics')
        if not material or not material.GetPrim().HasAPI(UsdPhysics.MaterialAPI):
            raise ValueError(f'Missing physics material: {prim.GetPath()}')
        source = material.GetPrim()
        mode = PhysxSchema.PhysxMaterialAPI(source).GetFrictionCombineModeAttr().Get() or 'average'
        if mode != 'average':
            raise ValueError(f'Expected baseline average mixing: {source.GetPath()} = {mode}')
        users = []
        for other in stage.Traverse():
            if other.HasAPI(UsdPhysics.CollisionAPI):
                bound, _ = UsdShade.MaterialBindingAPI(other).ComputeBoundMaterial(materialPurpose='physics')
                if bound and bound.GetPath() == material.GetPath():
                    users.append(str(other.GetPath()))
        pending.append((prim, material, sorted(users)))
    report = []
    for index, (prim, source, users) in enumerate(pending):
        target = UsdShade.Material.Define(stage, root + f'/ContactModelMin/support_{index}')
        target.GetPrim().GetReferences().AddInternalReference(source.GetPath())
        PhysxSchema.PhysxMaterialAPI.Apply(target.GetPrim()).CreateFrictionCombineModeAttr('min')
        UsdShade.MaterialBindingAPI.Apply(prim).Bind(target, materialPurpose='physics')
        bound, _ = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial(materialPurpose='physics')
        if bound.GetPath() != target.GetPath():
            raise ValueError(f'Stronger inherited binding prevents contact model: {prim.GetPath()}')
        report.append({'collider': str(prim.GetPath()), 'source_material': str(source.GetPath()),
                       'selected_material': str(target.GetPath()), 'source_material_users': users,
                       'before': 'average', 'after': 'min',
                       'readback_scope': 'Composed USD; enum unavailable in native tensor getter'})
    return report


def spawn_min_support(prim_path, cfg, translation=None, orientation=None, **kwargs):
    """Use the pinned USD spawner, then scope mixing to each spawned support instance."""
    import isaaclab.sim as sim
    prim = sim.spawn_from_usd(prim_path, cfg, translation, orientation, **kwargs)
    stage = sim.get_current_stage()
    for path in sim.find_matching_prim_paths(prim_path):
        name = path.rsplit('/', 1)[-1]
        report = apply_min_contact(stage, path, COLLIDERS[name])
        print('SUPPORT_CONTACT_MODEL', json.dumps(report), flush=True)
    return prim
