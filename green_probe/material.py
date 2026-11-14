"""Optional hand-only implicit contact spring assumption, authored before physics."""
import copy
import re


def configure_hand_material(spawn, stiffness):
    """Keep the original Green spawner/mimic checks and every existing spawn field."""
    from isaaclab.utils import configclass
    assert stiffness in (500.,1000.)
    @configclass
    class HandContactCfg(type(spawn)):
        hand_contact_stiffness: float = stiffness
        hand_contact_damping: float = 1.
    result = HandContactCfg()
    for name,value in vars(spawn).items():
        setattr(result,name,copy.deepcopy(value))
    result.func = spawn_hand_material
    return result


def spawn_hand_material(prim_path,cfg,translation=None,orientation=None):
    from pxr import UsdPhysics
    from green_arena.embodiment import spawn_green
    from green_arena.inputs import load_inputs
    from isaaclab.sim.utils import get_current_stage, bind_physics_material
    from isaaclab_physx.sim.spawners.materials import PhysxRigidBodyMaterialCfg
    prim = spawn_green(prim_path,cfg,translation,orientation)
    source = load_inputs()
    descendants = {'left_hand_base_link','right_hand_base_link'}
    while True:
        expanded = descendants | {j.find('child').get('link') for j in source.findall('joint') if j.find('parent').get('link') in descendants}
        if expanded == descendants:
            break
        descendants = expanded
    stage, path = get_current_stage(), '/World/GreenProbeHandContact'
    material = PhysxRigidBodyMaterialCfg(static_friction=.5,dynamic_friction=.5,restitution=0.,
        compliant_contact_stiffness=cfg.hand_contact_stiffness,
        compliant_contact_damping=cfg.hand_contact_damping,
        compliant_contact_acceleration_spring=False)
    material.func(path,material)
    count = 0
    for collider in stage.Traverse():
        if not re.fullmatch(prim_path+'/.*',str(collider.GetPath())) or not collider.HasAPI(UsdPhysics.CollisionAPI):
            continue
        body = collider
        while body and not body.HasAPI(UsdPhysics.RigidBodyAPI):
            body = body.GetParent()
        if body and body.GetName() in descendants:
            assert bind_physics_material(str(collider.GetPath()),path,stage=stage)
            count += 1
            print('HAND_CONTACT_MATERIAL',str(collider.GetPath()),cfg.hand_contact_stiffness,cfg.hand_contact_damping,flush=True)
    assert count >= 26 and count % 26 == 0, 'Incomplete hand-only material binding'
    return prim


def material_audit(robot,stage):
    from pxr import UsdPhysics, UsdShade
    from green_probe.audit import _values
    bindings = {}
    for prim in stage.Traverse():
        if '/Robot/' in str(prim.GetPath()) and prim.HasAPI(UsdPhysics.CollisionAPI):
            material,relationship = UsdShade.MaterialBindingAPI(prim).ComputeBoundMaterial('physics')
            bindings[str(prim.GetPath())] = str(material.GetPath()) if material else None
    native = robot.root_view.get_compliant_material_properties()
    return dict(bindings=bindings,native_compliance=[_values(value) for value in native],
        material_attributes={a.GetName():repr(a.Get()) for a in stage.GetPrimAtPath('/World/GreenProbeHandContact').GetAttributes()})
