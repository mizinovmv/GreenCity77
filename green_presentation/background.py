"""Spawn genuine SimReady scenery with every physical capability disabled."""
from isaaclab.sim.utils import clone


def disable_physics(root):
    """Disable authored neutral USD physics as well as backend variant additions."""
    from pxr import Usd, UsdPhysics
    prims = list(Usd.PrimRange(root, Usd.TraverseInstanceProxies()))
    for prim in prims:
        if prim.HasAPI(UsdPhysics.RigidBodyAPI):
            UsdPhysics.RigidBodyAPI(prim).CreateRigidBodyEnabledAttr(False)
        if prim.HasAPI(UsdPhysics.CollisionAPI):
            UsdPhysics.CollisionAPI(prim).CreateCollisionEnabledAttr(False)
        if prim.IsA(UsdPhysics.Joint):
            UsdPhysics.Joint(prim).CreateJointEnabledAttr(False)
        if prim.HasAPI(UsdPhysics.ArticulationRootAPI):
            prim.RemoveAPI(UsdPhysics.ArticulationRootAPI)


@clone
def spawn_visual_background(prim_path, cfg, translation=None, orientation=None, **kwargs):
    """Disable physics before cloning, without changing source files or geometry."""
    from isaaclab.sim.spawners.from_files import spawn_from_usd
    from pxr import Usd, UsdGeom, UsdPhysics
    import json
    from pathlib import Path
    root = spawn_from_usd(prim_path, cfg, translation, orientation, **kwargs)
    disable_physics(root)
    prims = list(Usd.PrimRange(root, Usd.TraverseInstanceProxies()))
    enabled = [str(p.GetPath()) for p in prims if
               (p.HasAPI(UsdPhysics.CollisionAPI) and UsdPhysics.CollisionAPI(p).GetCollisionEnabledAttr().Get()) or
               (p.HasAPI(UsdPhysics.RigidBodyAPI) and UsdPhysics.RigidBodyAPI(p).GetRigidBodyEnabledAttr().Get()) or
               (p.IsA(UsdPhysics.Joint) and UsdPhysics.Joint(p).GetJointEnabledAttr().Get()) or
               p.HasAPI(UsdPhysics.ArticulationRootAPI)]
    if enabled:
        raise RuntimeError(f'Background still has active physics: {enabled}')
    bounds = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default', 'render', 'proxy']).ComputeWorldBound(root).ComputeAlignedRange()
    Path('background-' + root.GetName() + '.json').write_text(json.dumps({
        'prim': str(root.GetPath()), 'source': cfg.usd_path, 'active_physics': enabled,
        'bounds_world': [list(bounds.GetMin()), list(bounds.GetMax())],
    }, indent=2) + '\n')
    return root
