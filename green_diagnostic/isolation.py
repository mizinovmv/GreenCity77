"""Conservative envelopes of actual collision geometry, sampled from native transforms."""
import numpy as np


def collision_radii(robot):
    from isaaclab.sim.utils import get_current_stage
    from pxr import Usd, UsdGeom, UsdPhysics
    stage = get_current_stage()
    cache = UsdGeom.BBoxCache(0., ['default', 'proxy', 'render', 'guide'], False, True)
    radii = np.zeros(robot.num_bodies)
    colliders = {}
    for prim in Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies()):
        if not str(prim.GetPath()).startswith('/World/envs/env_0/Robot/') or not prim.HasAPI(UsdPhysics.CollisionAPI):
            continue
        body = prim
        while body and not body.HasAPI(UsdPhysics.RigidBodyAPI):
            body = body.GetParent()
        if not body or body.GetName() not in robot.body_names:
            raise RuntimeError(f'Unmapped actual collision body: {prim.GetPath()}')
        box = cache.ComputeRelativeBound(prim, body).ComputeAlignedRange()
        if box.IsEmpty():
            raise RuntimeError(f'Empty collision bounds: {prim.GetPath()}')
        radius = np.linalg.norm(np.maximum(np.abs(box.GetMin()), np.abs(box.GetMax())))
        index = robot.body_names.index(body.GetName())
        radii[index] = max(radii[index], radius)
        colliders[str(prim.GetPath())] = {'body': body.GetName(), 'radius_m': radius}
    from green_arena.inputs import load_inputs
    source = load_inputs()
    expected = {link.get('name'): len(link.findall('collision')) for link in source.findall('link') if link.findall('collision')}
    observed = {name: sum(row['body'] == name for row in colliders.values()) for name in expected}
    if expected != observed:
        raise RuntimeError(f'Incomplete actual collision inventory: {expected} != {observed}')
    if not colliders or not np.isfinite(radii).all():
        raise RuntimeError('Actual collision envelope inventory missing')
    # Inflate by measured native contact offsets, plus 1cm for convex cooking tolerances.
    import warp as wp
    offsets = wp.to_torch(robot.root_view.get_contact_offsets()).cpu().numpy()
    padding = float(np.max(offsets)) + .01
    return radii + padding, {'colliders': colliders, 'native_max_contact_offset_m': padding - .01,
                             'cooking_padding_m': .01, 'body_radii_m': (radii + padding).tolist()}
