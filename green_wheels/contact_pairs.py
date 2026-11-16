"""Read-only detailed contacts using the shipped Sim 6.2 tensor interface."""
import math


def contact_points(forces, points, normals, separations, count, start):
    """Decode one native pair slice. dt=1 at readback keeps impulses in N s."""
    if count < 0 or (count and (start < 0 or any(start+count > len(v)
                                              for v in (forces, points, normals, separations)))):
        raise ValueError('Truncated native contact slice')
    rows = []
    for k in range(start, start+count):
        values = [*forces[k], *points[k], *normals[k], *separations[k]]
        if not all(math.isfinite(v) for v in values):
            raise ValueError('Nonfinite native contact point')
        rows.append(dict(normal_impulse_ns=forces[k][0], point_w=points[k],
                         normal_w=normals[k], separation_m=separations[k][0]))
    return rows


class NativePairs:
    """Exact-path views: each lower-leg body versus every actual collider body + plane."""
    def __init__(self, env):
        from isaaclab.sim.utils import get_current_stage
        from pxr import Usd, UsdGeom, UsdPhysics
        from .rl_audit import save
        stage = get_current_stage()
        bodies, colliders = set(), []
        cache = UsdGeom.BBoxCache(0., ['default', 'proxy', 'render', 'guide'], False, True)
        for prim in Usd.PrimRange.Stage(stage, Usd.TraverseInstanceProxies()):
            path = str(prim.GetPath())
            if not prim.HasAPI(UsdPhysics.CollisionAPI):
                continue
            if '/Robot/' in path:
                parent = prim
                while parent and not parent.HasAPI(UsdPhysics.RigidBodyAPI):
                    parent = parent.GetParent()
                if not parent:
                    raise RuntimeError('Collider without rigid body: '+path)
                bodies.add(str(parent.GetPath()))
            elif '/Ground/' in path:
                bodies.add(path)
            else:
                continue
            bounds = cache.ComputeRelativeBound(prim, parent).ComputeAlignedRange() if '/Robot/' in path else None
            colliders.append(dict(path=path, body=str(parent.GetPath()) if bounds is not None else None,
                body_local_bounds=[list(bounds.GetMin()), list(bounds.GetMax())] if bounds is not None else None, attributes={a.GetName(): str(a.Get())
                for a in prim.GetAttributes() if a.GetName().startswith(('physics:', 'physx'))},
                relationships={r.GetName(): [str(p) for p in r.GetTargets()] for r in prim.GetRelationships()}))
        filters = sorted(bodies)
        sensors = [p for p in filters if '/Robot/' in p and any(n in p.rsplit('/', 1)[-1]
                    for n in ('wheel', 'ankle_roll_link', 'ankle_pitch_link', 'knee_pitch_link'))]
        required = ('left_wheel', 'right_wheel', 'left_wheel_adapter', 'right_wheel_adapter',
                    'left_ankle_roll_link', 'right_ankle_roll_link',
                    'left_knee_pitch_link', 'right_knee_pitch_link')
        for name in required:
            if sum(p.rsplit('/', 1)[-1] == name for p in sensors) != env.num_envs:
                raise RuntimeError('Incomplete lower-leg collider inventory: '+name)
        sim_view = env.scene['left_contact']._physics_sim_view
        self.views = []
        metadata = []
        for path in sensors:
            view = sim_view.create_rigid_contact_view(path, filter_patterns=filters, max_contact_data_count=4096)
            if list(view.sensor_paths) != [path] or view.filter_count != len(filters):
                raise RuntimeError('Native contact view mapping mismatch')
            actual_filters = view.filter_paths
            # Native API exposes one filter-path list for each sensor row.
            if len(actual_filters) == 1 and isinstance(actual_filters[0], (list, tuple)):
                actual_filters = actual_filters[0]
            if list(actual_filters) != filters:
                raise RuntimeError(f'Native filter order mismatch: {actual_filters}')
            self.views.append((path, filters, view))
            metadata.append(dict(sensor=path, filters=filters, capacity=view.max_contact_data_count))
        self.env = env
        root = stage.GetPrimAtPath('/World/envs/env_0/Robot')
        save('contact-pair-maps.json', dict(views=metadata, colliders=colliders,
            root_attributes={a.GetName(): str(a.Get()) for a in root.GetAttributes()},
            root_relationships={r.GetName(): [str(p) for p in r.GetTargets()] for r in root.GetRelationships()},
            method='installed omni.physics.tensors 110.4.4 get_normal_contact_data(dt=1)',
            missing='joint solver impulses/order; convex cooked surfaces not inferred from USD bounds'))

    def sample(self):
        import torch
        import warp as wp
        def cpu(value):
            return (value if isinstance(value, torch.Tensor) else wp.to_torch(value)).cpu().tolist()
        rows = []
        for sensor, filters, view in self.views:
            raw = view.get_normal_contact_data(dt=1.)
            count, start = map(cpu, raw[4:])
            for j, n in enumerate(count[0]):
                if n:
                    k = start[0][j]
                    data = [cpu(v[k:k+n]) for v in raw[:4]]
                    rows.append(dict(sensor=sensor, other=filters[j], points=contact_points(
                        *data, n, 0)))
        return rows
