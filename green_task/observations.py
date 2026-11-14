"""Live all-link geometry sampler. Import USD/torch only after AppLauncher."""
from itertools import product
from math import hypot, isfinite

TOOL_PACKAGES = dict(zip(
    ('rubber_mallet', 'combination_pliers', 'phillips_screwdriver', 'adjustable_wrench'),
    ('handTool_hammer_rubberMallet_a01', 'handTool_pliers_combination_a01',
     'handTool_screwdriver_phillips_ph2_a01', 'handTool_wrench_adjustable_a01')))
INTERIOR = ((-.28, -.22, 0.), (.28, .22, .12))  # PR8 box_cardboard_open_a01 certificate


def corners(low, high):
    if not all(isfinite(v) for v in (*low, *high)) or any(a > b for a, b in zip(low, high)):
        raise ValueError('Invalid geometry bounds')
    return list(product(*zip(low, high)))


def maximum_speed(vectors):
    if not vectors or not all(len(v) == 3 and all(isfinite(x) for x in v) for v in vectors):
        raise ValueError('Missing/nonfinite all-link velocity evidence')
    return tuple(max(vectors, key=lambda v: hypot(*v)))


def tensor(value):
    return value.torch if hasattr(value, "torch") else value


class LiveGeometry:
    """Cache immutable geometry in body frames; read moving bodies from PhysX tensors.

    Construct before physics moves from authored initial transforms. roots maps
    scene names to env0 USD roots; reject unmapped geometry rather than ignore it.
    Includes every boundable (visual and collision), all eight bound corners,
    authored nested rotation/scale, inherited scale and stage metres-per-unit.
    """
    def __init__(self, env, stage, roots, *, packages=None, selected_bodies=None):
        import torch
        from pxr import Gf, Usd, UsdGeom, UsdPhysics
        self.env, self.points, self.body_indices = env, {}, {}
        self.packages = TOOL_PACKAGES if packages is None else packages
        selected_bodies = selected_bodies or {}
        unit = UsdGeom.GetStageMetersPerUnit(stage)
        cache = UsdGeom.BBoxCache(Usd.TimeCode.Default(), ['default', 'render', 'proxy', 'guide'], useExtentsHint=False, ignoreVisibility=True)
        xforms = UsdGeom.XformCache()
        for name in self.packages:
            asset = env.scene[name]
            root = stage.GetPrimAtPath(roots[name])
            assert root, f'Missing scene root: {roots[name]}'
            bodies = {}
            for prim in Usd.PrimRange(root):
                if prim.HasAPI(UsdPhysics.RigidBodyAPI):
                    assert prim.GetName() not in bodies, 'Ambiguous backend body name'
                    bodies[prim.GetName()] = prim
            assert set(bodies) == set(asset.body_names), 'USD/backend body-name mismatch'
            local_points = [[] for _ in asset.body_names]
            for prim in Usd.PrimRange(root):
                if not prim.IsA(UsdGeom.Boundable):
                    continue
                ancestor, collision = prim, False
                while ancestor:
                    collision |= ancestor.HasAPI(UsdPhysics.CollisionAPI)
                    ancestor = ancestor.GetParent()
                if UsdGeom.Imageable(prim).ComputePurpose() == 'guide' and not collision:
                    continue
                body = prim
                while body and body not in bodies.values():
                    body = body.GetParent()
                assert body, f'Geometry without a live rigid body: {prim.GetPath()}'
                index = asset.body_names.index(body.GetName())
                # Strip only rigid pose; world-scale remains baked into metre points.
                T_W_B = xforms.GetLocalToWorldTransform(body)
                rotation = T_W_B.ExtractRotation()
                translation = T_W_B.ExtractTranslation()
                bound = cache.ComputeWorldBound(prim)
                box, matrix = bound.GetRange(), bound.GetMatrix()
                for point in corners(tuple(box.GetMin()), tuple(box.GetMax())):
                    point_W = matrix.Transform(Gf.Vec3d(*point))
                    point_B = rotation.GetInverse().TransformDir(point_W - translation) * unit
                    local_points[index].append(tuple(point_B))
            selected = selected_bodies.get(name, set(asset.body_names))
            assert selected <= set(asset.body_names), 'Unknown selected hand body'
            if name not in selected_bodies:
                assert all(local_points), 'Every articulated link needs geometry coverage'
            indices = [i for i, body in enumerate(asset.body_names) if body in selected and local_points[i]]
            assert indices, 'No selected geometry evidence'
            self.body_indices[name] = indices
            self.points[name] = [torch.tensor(local_points[i], device=env.device, dtype=torch.float32) for i in indices]

    def sample(self):
        import torch
        from isaaclab.utils.math import quat_apply, quat_apply_inverse
        env, tools = self.env, {}
        crate = tensor(env.scene['crate'].data.root_link_pose_w)
        for name, package in self.packages.items():
            data = env.scene[name].data
            poses = tensor(data.body_link_pose_w)
            valid_pose = (torch.isfinite(poses).all(dim=(1, 2))
                          & ((poses[:, :, 3:7].norm(dim=-1) - 1.).abs() < 1e-3).all(dim=1)
                          & torch.isfinite(crate).all(dim=1)
                          & ((crate[:, 3:7].norm(dim=-1) - 1.).abs() < 1e-3))
            points_C = []
            for link, points_B in zip(self.body_indices[name], self.points[name]):
                count = points_B.shape[0]
                q_W_B = poses[:, link, None, 3:7].expand(-1, count, -1)
                points_W = quat_apply(q_W_B.reshape(-1, 4), points_B.expand(env.num_envs, -1, -1).reshape(-1, 3))
                points_W = points_W.reshape(env.num_envs, count, 3) + poses[:, link, None, :3]
                q_W_C = crate[:, None, 3:7].expand(-1, count, -1)
                points_C.append(quat_apply_inverse(q_W_C.reshape(-1, 4),
                    (points_W - crate[:, None, :3]).reshape(-1, 3)).reshape(env.num_envs, count, 3))
            link_bounds_C = [(p.amin(1).tolist(), p.amax(1).tolist()) for p in points_C]
            points_C = torch.cat(points_C, dim=1)
            linear = tensor(data.body_lin_vel_w).tolist()
            angular = tensor(data.body_ang_vel_w).tolist()
            tools[package] = []
            for e in range(env.num_envs):
                try:
                    linear_max, angular_max = maximum_speed(linear[e]), maximum_speed(angular[e])
                except ValueError:
                    linear_max = angular_max = (float('nan'),) * 3
                low = points_C[e].amin(0).tolist() if valid_pose[e] else [float('nan')] * 3
                high = points_C[e].amax(0).tolist() if valid_pose[e] else [float('nan')] * 3
                tools[package].append(dict(min_C=low, max_C=high,
                    link_bounds_C=[(bound_low[e], bound_high[e]) for bound_low, bound_high in link_bounds_C] if valid_pose[e] else [],
                    linear_velocity_W=linear_max, angular_velocity_W=angular_max))
        return tools
