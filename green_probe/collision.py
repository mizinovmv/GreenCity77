"""Read-only native collider-envelope audit; never author replacement colliders."""
from itertools import product
from green_task.observations import LiveGeometry, tensor


class CookedGeometry(LiveGeometry):
    """Cache native collider bounds in rigid link frames before rollout.

    Property queries cover primitives, convex and SDF shapes. Convex vertices are
    also retained where applicable. Bounds are conservative, not exact SDF distance.
    Paused setup queries complete before play/reset and the rollout certificate.
    """
    def __init__(self, env, stage, roots, packages, descendants):
        import time
        import torch
        import omni.kit.app
        from pxr import Gf, Usd, UsdGeom, UsdPhysics, UsdUtils, PhysicsSchemaTools
        from omni.physx import get_physx_cooking_interface, get_physx_property_query_interface
        from omni.physx.bindings._physx import PhysxCollisionRepresentationResult, PhysxPropertyQueryResult
        self.env, self.packages = env, packages
        self.points, self.body_indices, self.audit = {}, {}, {}
        stage_id = UsdUtils.StageCache.Get().Insert(stage).ToLongInt()
        cooking, query = get_physx_cooking_interface(), get_physx_property_query_interface()
        xforms, unit = UsdGeom.XformCache(), UsdGeom.GetStageMetersPerUnit(stage)
        # Setup only: paused Kit updates may dispatch read-only query callbacks.
        # Every callback completes before play/reset and before the rollout guard.
        env.sim.pause()
        try:
            for name, root in roots.items():
                asset = env.scene[name]
                local = [[] for _ in asset.body_names]
                bodies = [p for p in Usd.PrimRange(stage.GetPrimAtPath(root))
                    if p.HasAPI(UsdPhysics.RigidBodyAPI) and
                    (name != 'robot' or p.GetName() in descendants)]
                for body in bodies:
                    records, finished, errors = [], [], []
                    def receive(info):
                        if info.result != PhysxPropertyQueryResult.VALID:
                            errors.append(str(info.result))
                            return
                        records.append(dict(path=str(PhysicsSchemaTools.intToSdfPath(info.path_id)),
                            native_aabb_local_m=[list(info.aabb_local_min),list(info.aabb_local_max)],
                            native_local_pos=list(info.local_pos), native_local_rot=list(info.local_rot), volume=info.volume))
                    query.query_prim(stage_id=stage_id, prim_id=PhysicsSchemaTools.sdfPathToInt(body.GetPath()),
                        timeout_ms=2000, collider_fn=receive, finished_fn=lambda:finished.append(True))
                    deadline = time.monotonic()+3.
                    while not finished and time.monotonic()<deadline:
                        omni.kit.app.get_app().update()
                    assert finished and not errors, (str(body.GetPath()),errors)
                    for record in records:
                        prim = stage.GetPrimAtPath(record['path'])
                        assert prim and prim.HasAPI(UsdPhysics.CollisionAPI)
                        record.update(body=body.GetName(), type=prim.GetTypeName(),
                            schemas=prim.GetAppliedSchemas(), attributes={a.GetName():repr(a.Get())
                            for a in prim.GetAttributes() if a.GetName().startswith(('physics:','physxCollision:','physxConvex','physxSDF'))})
                        # Native property-query AABBs cover SDF/primitive shapes too;
                        # convex representation alone legitimately returns no hulls for SDF.
                        vertices = list(product(*zip(*record['native_aabb_local_m'])))
                        if prim.IsA(UsdGeom.Mesh) and UsdPhysics.MeshCollisionAPI(prim).GetApproximationAttr().Get() in ('convexHull','convexDecomposition'):
                            def receive_convex(result, convexes):
                                assert result == PhysxCollisionRepresentationResult.RESULT_VALID, str(result)
                                record['hulls'] = [[list(p) for p in hull.vertices] for hull in convexes]
                            cooking.request_convex_collision_representation(stage_id=stage_id,
                                collision_prim_id=PhysicsSchemaTools.sdfPathToInt(prim.GetPath()),
                                run_asynchronously=False, on_result=receive_convex)
                            assert record.get('hulls'), record['path']
                        mesh_world, body_world = xforms.GetLocalToWorldTransform(prim), xforms.GetLocalToWorldTransform(body)
                        rotation, translation = body_world.ExtractRotation(), body_world.ExtractTranslation()
                        points = [tuple(rotation.GetInverse().TransformDir(mesh_world.Transform(Gf.Vec3d(*p))-translation)*unit) for p in vertices]
                        local[asset.body_names.index(body.GetName())].extend(points)
                        record['points_body_m'] = points
                        self.audit[record['path']] = record
                indices = [i for i,p in enumerate(local) if p]
                assert indices, 'Missing native collider bounds: '+name
                self.body_indices[name] = indices
                self.points[name] = [torch.tensor(local[i],device=env.device,dtype=torch.float32) for i in indices]
        finally:
            env.sim.play()
            env.reset()


class CombinedGeometry:
    """Release requires separation of both visual bounds and baseline cooked bounds."""
    def __init__(self, visual, cooked):
        self.visual, self.cooked = visual, cooked

    def sample(self):
        visual, cooked = self.visual.sample(), self.cooked.sample()
        for package, rows in visual.items():
            for i,row in enumerate(rows):
                native = cooked[package][i]
                row['min_C'] = [min(a,b) for a,b in zip(row['min_C'],native['min_C'])]
                row['max_C'] = [max(a,b) for a,b in zip(row['max_C'],native['max_C'])]
                row['link_bounds_C'] += native['link_bounds_C']
        return visual


def support_rays(env, name):
    """Read actual native bench surfaces before rollout; no guessed table height."""
    from omni.physx import get_physx_scene_query_interface
    query, rows = get_physx_scene_query_interface(), []
    for i, position in enumerate(tensor(env.scene[name].data.root_pos_w).tolist()):
        for dx,dy in product((-.16,0.,.16),(-.02,0.,.02)):
            hits = []
            def receive(hit):
                def value(key, legacy=None):
                    return hit.get(legacy or key) if isinstance(hit,dict) else getattr(hit,key)
                hits.append(dict(position=list(value('position')),normal=list(value('normal')),
                    collision=str(value('collision')),body=str(value('rigid_body','rigidBody')),
                    distance=float(value('distance'))))
                return True
            origin = [position[0]+dx,position[1]+dy,3.]
            query.raycast_all(origin,(0.,0.,-1.),4.,receive)
            rows.append(dict(env=i,origin=origin,hits=hits))
    return rows
