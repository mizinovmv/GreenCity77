"""Scene physics witness for the committed profile: baseline, physical impulse, dwell and isolated reset. Not a robot rollout."""
import argparse, json, sys, hashlib, faulthandler, time, os, traceback
faulthandler.enable()
faulthandler.dump_traceback_later(90, repeat=True)
print('STAGE_START', os.getpid(), time.time(), flush=True)
from pathlib import Path
from isaaclab.app import AppLauncher
parser = argparse.ArgumentParser()
parser.add_argument('--contact-model', choices=['baseline', 'support-min-candidate'], default=None)
parser.add_argument('--cache', required=True)
parser.add_argument('--layout', choices=['table', 'container'], required=True)
parser.add_argument('--output', required=True)
parser.add_argument('--num-envs', type=int, default=100)
parser.add_argument('--source-head', required=True)
AppLauncher.add_app_launcher_args(parser)
args = parser.parse_args()
N = args.num_envs
args.multi_gpu = False
print('STAGE_KIT_LAUNCH', args.device, vars(args), flush=True)
app = AppLauncher(args).app
print('STAGE_KIT_READY', flush=True)
passed = False
try:
    print('STAGE_IMPORT_TORCH', flush=True)
    import torch
    import warp as wp
    import carb
    print('GPU_RESOLVED', torch.cuda.current_device(), carb.settings.get_settings().get('/renderer/multiGpu/enabled'), carb.settings.get_settings().get('/renderer/multiGpu/activeCudaGpus'), flush=True)
    print('STAGE_IMPORT_SIM', flush=True)
    import isaaclab.sim as sim
    print('STAGE_IMPORT_SCENE', flush=True)
    from isaaclab.scene import InteractiveScene, InteractiveSceneCfg
    from isaaclab.sensors import ContactSensorCfg
    from isaaclab.utils.math import quat_apply, quat_inv
    print('STAGE_IMPORT_PXR', flush=True)
    from pxr import Usd, UsdGeom, UsdPhysics
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scenes.green_factory import make_scene, simulation_configuration
    from scenes.settling import motion_window_pass, support_window_pass
    from isaaclab_arena.utils.pose import Pose
    print('STAGE_IMPORT_ARENA_DONE', flush=True)
    project = Path(__file__).resolve().parents[1]
    audit = json.load(open(project / 'configs/factory_asset_sources.generated.json'))
    boundary = json.load(open(project / 'configs/container_boundary.generated.json'))
    config = json.load(open(project / 'configs/green_factory_collect.json'))
    tools = config['task']['objects']
    DT = config['runtime']['physics_dt_s']
    TOTAL = round(config['runtime'].get('scene_settle_duration_s', 12.) / DT)
    DWELL = round(1 / DT)
    START = TOTAL - DWELL
    model = audit['contact_profile']
    spring = model['cardboard_normal_contact']
    print('STAGE_MAKE_SCENE', flush=True)
    description = make_scene(args.cache, contact_model=args.contact_model)
    print('STAGE_MAKE_SCENE_DONE', flush=True)
    if args.layout == 'container':
        for (name, (x, y)) in zip(tools, [(0, -0.14), (-0.13, 0.02), (0.13, 0.02), (0, 0.15)]):
            item = description.assets[name]
            (lo, hi) = item.get_bounding_box().get_axis_aligned_bounds()
            (lo, hi) = (lo[0].tolist(), hi[0].tolist())
            item.set_initial_pose(Pose(position_xyz=(10.76 + x - (lo[0] + hi[0]) / 2, 1.15 + y - (lo[1] + hi[1]) / 2, 0.025 - lo[2])))
    simulation = sim.SimulationContext(simulation_configuration(args.device))
    cfg = InteractiveSceneCfg(num_envs=N, env_spacing=config['runtime']['env_spacing_m'], replicate_physics=False)
    for (name, asset) in description.assets.items():
        if name in audit['assets']:
            asset.object_cfg.spawn.activate_contact_sensors = False
        setattr(cfg, name, asset.object_cfg)
    target = 'crate' if args.layout == 'container' else 'workbench'
    target_body = next(iter(audit['assets'][target]['inspection']['rigid_bodies'])).removeprefix('/RootNode')
    contact_ids = {}
    for name in tools:
        contact_ids[name] = []
        for (j, raw) in enumerate(audit['assets'][name]['inspection']['rigid_bodies']):
            body = raw.removeprefix('/RootNode')
            key = 'contact_' + name + '_' + str(j)
            contact_ids[name].append(key)
            setattr(cfg, key, ContactSensorCfg(prim_path='{ENV_REGEX_NS}/' + name + body, filter_prim_paths_expr=['{ENV_REGEX_NS}/' + target + target_body], update_period=0.0, track_contact_points=True, max_contact_data_count_per_prim=512))
    crate_body = next(iter(audit['assets']['crate']['inspection']['rigid_bodies'])).removeprefix('/RootNode')
    cfg.crate_ground = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/crate' + crate_body, filter_prim_paths_expr=['{ENV_REGEX_NS}/floor/geometry/mesh'], update_period=0.0, track_contact_points=True, max_contact_data_count_per_prim=512)
    print('CONTROLLED_FRICTION_ANCHOR_CORRELATION .001m vs default .025m; native geometry/materials/damping/solver unchanged', flush=True)
    print('STAGE_BUILD_PHYSICS', flush=True)
    scene = InteractiveScene(cfg)
    print('ACTUAL_ENV_ORIGINS', scene.env_origins.tolist(), 'FINAL_CONFIG_SPACING', config['runtime']['env_spacing_m'], flush=True)
    external_flush_counts = {n: 0 for n in tools + ['crate', 'workbench']}

    def flush_active_external_only():
        for n in external_flush_counts:
            asset = scene[n]
            if asset.instantaneous_wrench_composer.active or asset.permanent_wrench_composer.active:
                asset.write_data_to_sim()
                external_flush_counts[n] += 1
    stage = sim.get_current_stage()
    from pxr import PhysxSchema
    for p in stage.Traverse():
        if p.HasAPI(UsdPhysics.RigidBodyAPI) and any(('/' + n + '/' in str(p.GetPath()) for n in tools + ['crate', 'workbench'])):
            PhysxSchema.PhysxContactReportAPI.Apply(p).CreateThresholdAttr(0.0)
    print('CONTROLLED_ARENA_ACTIVATION_FALSE manual native report API; automatic sleep energy', config['runtime'].get('automatic_sleep_threshold_m2_s2'), 'seven tool-link sensors plus crate_ground', flush=True)
    material_audit = []
    for p in stage.Traverse():
        if '/crate/PhysicsMaterials/' in str(p.GetPath()) and p.HasAPI(UsdPhysics.MaterialAPI):
            m = PhysxSchema.PhysxMaterialAPI(p)
            material_audit.append({'path': str(p.GetPath()), 'k_N_m': m.GetCompliantContactStiffnessAttr().Get(), 'c_N_s_m': m.GetCompliantContactDampingAttr().Get(), 'acceleration': m.GetCompliantContactAccelerationSpringAttr().Get()})
    print('SELECTED_SOURCE_MATERIAL_READBACK', material_audit, flush=True)
    print('STAGE_RESET', flush=True)
    simulation.reset()
    print('STAGE_RESET_DONE', flush=True)
    print('ACTUAL_SOURCE_SLEEP_AFTER_RESET', [(str(p.GetPath()), PhysxSchema.PhysxRigidBodyAPI(p).GetSleepThresholdAttr().Get()) for p in stage.Traverse() if '/env_0/' in str(p.GetPath()) and p.HasAPI(UsdPhysics.RigidBodyAPI)], flush=True)
    faulthandler.cancel_dump_traceback_later()
    print('INIT_STACK_TIMER_CANCELLED_AFTER_RESET', flush=True)
    native_material = scene['crate'].root_view.get_compliant_material_properties()[0].numpy().tolist()
    assert len(native_material) == N and all((any((abs(pair[0] - spring['stiffness_N_m']) < 0.01 and abs(pair[1] - spring['damping_N_s_m']) < 0.01 for pair in row)) for row in native_material)), 'candidate missing from a native environment'
    print('CANDIDATE_MATERIAL_NATIVE_UNIQUE', sorted(set((tuple(pair) for env in native_material for pair in env))), flush=True)
    assert all((row['k_N_m'] == spring['stiffness_N_m'] and row['c_N_s_m'] == spring['damping_N_s_m'] and (row['acceleration'] == False) for row in material_audit))
    assert any((abs(pair[0] - spring['stiffness_N_m']) < 0.01 and abs(pair[1] - spring['damping_N_s_m']) < 0.01 for env in native_material for pair in env)), 'native material does not match candidate'
    native_drive_properties = {}
    for n in ['combination_pliers', 'adjustable_wrench', 'workbench']:
        a = scene[n]
        native_drive_properties[n] = {'joints': a.joint_names, 'stiffness': a.root_view.get_dof_stiffnesses().numpy()[0].tolist(), 'damping': a.root_view.get_dof_dampings().numpy()[0].tolist()}
    print('NATIVE_UNCHANGED_PASSIVE_DRIVES', native_drive_properties, flush=True)
    wrench = scene['adjustable_wrench']
    knurl = wrench.joint_names.index('joint_knurl_01_joint_00')
    model = audit['contact_profile']
    actual_friction = [float(getattr(wrench.data, n).torch[0, knurl]) for n in ['joint_friction_coeff', 'joint_dynamic_friction_coeff', 'joint_viscous_friction_coeff']]
    expected_friction = [model['knurl'][n] for n in ['static_friction_Nm', 'dynamic_friction_Nm', 'viscous_friction_Nm_s_rad']]
    print('PRODUCTION_PROFILE_FRICTION', actual_friction, expected_friction, flush=True)
    assert all((abs(a - b) < 1e-09 for (a, b) in zip(actual_friction, expected_friction)))
    import omni.physx
    from pxr import UsdUtils, PhysicsSchemaTools
    from omni.physx.bindings._physx import PhysxCollisionRepresentationResult
    cooking = omni.physx.get_physx_cooking_interface()
    cooked = []

    def capture(result, convexes):
        print('COOKED_RESULT', result, 'HULLS', len(convexes), flush=True)
        assert result == PhysxCollisionRepresentationResult.RESULT_VALID
        for d in convexes:
            points = [[v.x, v.y, v.z] for v in d.vertices]
            indices = list(d.indices)
            faces = [indices[x.index_base:x.index_base + x.num_vertices] for x in d.polygons]
            cooked.append(dict(mesh=str(p.GetPath()), points=points, faces=faces))
    for p in stage.Traverse():
        if any(('/env_0/' + n + '/' in str(p.GetPath()) for n in ['crate', 'phillips_screwdriver', 'rubber_mallet'])) and p.IsA(UsdGeom.Mesh) and p.HasAPI(UsdPhysics.CollisionAPI):
            cooking.request_convex_collision_representation(stage_id=UsdUtils.StageCache.Get().GetId(stage).ToLongInt(), collision_prim_id=PhysicsSchemaTools.sdfPathToInt(p.GetPath()), run_asynchronously=False, on_result=capture)
    cooked_bytes = json.dumps(cooked).encode()
    Path(args.output.replace('.json', '.cooked.json')).write_bytes(cooked_bytes)
    assert hashlib.sha256(cooked_bytes).hexdigest() == model['expected_cooked_geometry_sha256'], 'Selected native geometry differs from certificate input'
    native_body_properties = {}
    for n in tools + ['crate', 'workbench']:
        a = scene[n]
        mass, inertia = a.data.body_mass.torch, a.data.body_inertia.torch
        assert mass.shape[0] == N and torch.equal(mass, mass[:1].expand_as(mass))
        assert torch.equal(inertia, inertia[:1].expand_as(inertia))
        native_body_properties[n] = {'body_names': a.body_names, 'mass_kg': mass.tolist(), 'inertia_kg_m2': inertia.tolist()}
        print('EFFECTIVE', n, 'mass', a.data.body_mass.torch[0].tolist(), 'inertia', a.data.body_inertia.torch[0].tolist(), flush=True)
        if hasattr(a.root_view, 'get_material_properties'):
            print('MATERIALS', n, a.root_view.get_material_properties().numpy()[0].tolist(), flush=True)
    native_joint_properties = {}
    joint_getters = ['get_dof_friction_properties', 'get_dof_limits', 'get_dof_stiffnesses',
                     'get_dof_dampings', 'get_dof_armatures', 'get_dof_max_forces', 'get_dof_max_velocities']
    for name in ['combination_pliers', 'adjustable_wrench', 'workbench']:
        asset = scene[name]
        properties = {}
        for getter in joint_getters:
            values = getattr(asset.root_view, getter)().numpy()
            assert values.shape[0] == N and (values == values[:1]).all(), (name, getter, 'native clone property mismatch')
            properties[getter] = values.tolist()
        native_joint_properties[name] = {'joint_names': asset.joint_names, 'properties': properties}
    native_friction = native_joint_properties['adjustable_wrench']['properties']['get_dof_friction_properties']
    assert all(all(abs(a - b) < 1e-9 for a, b in zip(row[knurl], expected_friction)) for row in native_friction), 'native bearing friction differs in an environment'
    a = scene['rubber_mallet']
    expected_mass = torch.tensor([0.5847614407539368], device=args.device)
    expected_I = torch.tensor([0.0013347793137654662, 0.0, 0.0, 0.0, 0.03410467877984047, 0.0, 0.0, 0.0, 0.0348493792116642], device=args.device)
    assert torch.allclose(a.data.body_mass.torch.reshape(N, -1), expected_mass.expand(N, 1), rtol=0, atol=1e-08), 'mallet mass changed'
    assert torch.allclose(a.data.body_inertia.torch.reshape(N, -1, 9), expected_I.expand(N, 1, 9), rtol=1e-06, atol=1e-09), 'mallet native inertia changed'
    print('MALLET_NATIVE_MASS_INERTIA_UNCHANGED_ALL_ENVS', flush=True)
    native_scene_attributes = {str(p.GetPath()): {a.GetName(): str(a.Get()) for a in p.GetAuthoredAttributes()} for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)}
    print('NATIVE_SCENE_ATTRIBUTES', native_scene_attributes, flush=True)
    scene_prim = stage.GetPrimAtPath('/physicsScene')
    assert scene_prim.GetAttribute('physxScene:minVelocityIterationCount').Get() == config['runtime'].get('solver_min_velocity_iterations', 0)
    print('NATIVE_JOINT_PROPERTIES_IDENTICAL_ALL_ENVS', N, flush=True)
    actor_solver_iterations = {}
    automatic_sleep_attributes = {}
    expected_sleep = config['runtime'].get('automatic_sleep_threshold_m2_s2')
    for prim in stage.Traverse():
        path = str(prim.GetPath())
        if not any('/' + role + '/' in path or path.endswith('/' + role) for role in audit['assets']):
            continue
        solver_values = {}
        for api, key in [(UsdPhysics.RigidBodyAPI, 'rigid'), (UsdPhysics.ArticulationRootAPI, 'articulation')]:
            if prim.HasAPI(api):
                schema = PhysxSchema.PhysxRigidBodyAPI(prim) if key == 'rigid' else PhysxSchema.PhysxArticulationAPI(prim)
                solver_values[key] = [schema.GetSolverPositionIterationCountAttr().Get(), schema.GetSolverVelocityIterationCountAttr().Get()]
                assert solver_values[key] == [config['runtime']['solver_position_iterations'], config['runtime']['solver_velocity_iterations']], (path, solver_values, 'composed solver count mismatch')
        if solver_values:
            actor_solver_iterations[path] = solver_values
        values = {}
        if prim.HasAPI(UsdPhysics.RigidBodyAPI):
            values['rigid_body_energy_m2_s2'] = PhysxSchema.PhysxRigidBodyAPI(prim).GetSleepThresholdAttr().Get()
        if prim.HasAPI(UsdPhysics.ArticulationRootAPI):
            values['articulation_energy_m2_s2'] = PhysxSchema.PhysxArticulationAPI(prim).GetSleepThresholdAttr().Get()
        if values:
            if expected_sleep is not None:
                assert all(v == expected_sleep for v in values.values()), (path, values, 'automatic-deactivation property mismatch')
            automatic_sleep_attributes[path] = values
    assert actor_solver_iterations, 'missing composed solver counts'
    print('COMPOSED_ACTOR_SOLVER_COUNTS', len(actor_solver_iterations), config['runtime']['solver_position_iterations'], config['runtime']['solver_velocity_iterations'], flush=True)
    assert automatic_sleep_attributes, 'missing automatic-deactivation readback'
    assert any('articulation_energy_m2_s2' in values for values in automatic_sleep_attributes.values()), 'missing articulation-root readback'
    print('AUTOMATIC_SLEEP_ENERGY_READBACK', expected_sleep, len(automatic_sleep_attributes), flush=True)
    scene.update(DT)
    initial = scene.get_state(is_relative=True)
    contacts = {n: torch.zeros(N, device=args.device) for n in tools}
    speed = {n: torch.zeros(N, device=args.device) for n in tools}
    angular = {n: torch.zeros(N, device=args.device) for n in tools}
    link_speeds = {}
    base_speeds = {}
    local_boxes = {}
    for name in tools:
        s = Usd.Stage.Open(str(Path(args.cache) / 'arena' / (name + '.usda')))
        mapping = []
        for raw in audit['assets'][name]['inspection']['rigid_bodies']:
            body = s.GetPrimAtPath('/Asset' + raw.removeprefix('/RootNode'))
            inverse = UsdGeom.Xformable(body).ComputeLocalToWorldTransform(Usd.TimeCode.Default()).GetInverse()
            points = []
            for p in Usd.PrimRange(body, Usd.TraverseInstanceProxies()):
                if p.IsA(UsdGeom.Mesh) and p.HasAPI(UsdPhysics.CollisionAPI):
                    matrix = UsdGeom.Xformable(p).ComputeLocalToWorldTransform(Usd.TimeCode.Default())
                    points.extend((tuple(inverse.Transform(matrix.Transform(v))) for v in UsdGeom.Mesh(p).GetPointsAttr().Get()))
            corners = torch.tensor(points, device=args.device, dtype=torch.float32)
            mapping.append((str(body.GetName()), corners))
        local_boxes[name] = mapping
    support_sum = {n: torch.zeros(N, device=args.device) for n in tools}
    post_support = {n: torch.zeros(N, device=args.device) for n in tools}
    weights = {n: float(scene[n].data.body_mass.torch[0].sum()) * 9.81 for n in tools}
    crate_weight = float(scene['crate'].data.body_mass.torch[0].sum()) * 9.81
    ground_support_sum = {phase: torch.zeros(N, device=args.device) for phase in ['baseline', 'post']}
    floor_guard = 0.003918815473583245 - 0.001

    def contact_force_by_link(n):
        values = [scene[key].data.normal_force_matrix_w for key in contact_ids[n]]
        assert all(v is not None for v in values), (n, 'missing filtered force')
        return torch.stack([v.torch.reshape(N, -1, 3).sum(dim=1) for v in values], dim=1)

    def filtered_force(n):
        return contact_force_by_link(n).sum(dim=1)

    contact_body_names = {n: [path.rsplit('/', 1)[-1] for path in audit['assets'][n]['inspection']['rigid_bodies']] for n in tools}
    link_support = {phase: {n: torch.zeros((N, len(contact_ids[n])), device=args.device) for n in tools} for phase in ['baseline', 'post']}
    print('STRICT_SUPPORT_GATE every source rigid link separate sensor (pinned filtered API singlebody/env);1s signed upward mean>.1weight; source floor front>=3.918815mm so every tool mesh vertex>=2.918815mm to reject ground-under-box support', contact_ids, weights, flush=True)
    import numpy as np
    observation = {}
    previous_pose = {}
    first_pose = {}
    dwell_inside = {}
    contact_samples = []
    contact_error_max = 0.0
    contact_capacity_max = 0.0

    def numpy(x):
        if hasattr(x, 'torch'):
            x = x.torch
        if torch.is_tensor(x):
            return x.detach().cpu().numpy()
        return x.numpy()

    def angle(a, b):
        a = a.double()
        b = b.double()
        v = a[..., :3] * b[..., 3:] - b[..., :3] * a[..., 3:] - torch.cross(a[..., :3], b[..., :3], dim=-1)
        w = (a * b).sum(-1)
        return 2 * torch.atan2(v.norm(dim=-1), w.abs())

    def observe_pose(phase, start=False):
        if start:
            observation[phase] = {}
            previous_pose[phase] = {}
            first_pose[phase] = {}
            dwell_inside[phase] = {n: torch.ones(N, dtype=torch.bool, device=args.device) for n in tools}
        for n in tools + ['crate', 'workbench']:
            pose = scene[n].data.body_com_pose_w.torch.reshape(N, -1, 7).clone()
            if start:
                previous_pose[phase][n] = pose
                first_pose[phase][n] = pose.clone()
                zero = torch.zeros((*pose.shape[:2], 2), device=args.device, dtype=torch.float64)
                observation[phase][n] = {'rate_peak': zero.clone(), 'extent': zero.clone(), 'path': zero.clone()}
                continue
            old = previous_pose[phase][n]
            origin = first_pose[phase][n]
            da = angle(pose[..., 3:], old[..., 3:])
            linear = (pose[..., :3] - old[..., :3]).double().norm(dim=-1)
            step = torch.stack((linear, da), dim=-1)
            extent = torch.stack(((pose[..., :3] - origin[..., :3]).double().norm(dim=-1), angle(pose[..., 3:], origin[..., 3:])), dim=-1)
            record = observation[phase][n]
            record['rate_peak'] = torch.maximum(record['rate_peak'], step / DT)
            record['extent'] = torch.maximum(record['extent'], extent)
            record['path'] += step
            previous_pose[phase][n] = pose
        if start:
            return
        crate_pose = scene['crate'].data.root_pose_w.torch
        (low, high) = map(lambda x: torch.tensor(x, device=args.device), boundary['containment_bounds_m'])
        for n in tools:
            a = scene[n]
            poses = a.data.body_pose_w.torch.reshape(N, -1, 7)
            for (body, points) in local_boxes[n]:
                k = len(points)
                pose = poses[:, a.body_names.index(body)]
                world = quat_apply(pose[:, None, 3:].expand(-1, k, -1).reshape(-1, 4), points[None].expand(N, -1, -1).reshape(-1, 3)).reshape(N, k, 3) + pose[:, None, :3]
                if args.layout == 'container':
                    local = quat_apply(quat_inv(crate_pose[:, 3:])[:, None, :].expand(-1, k, -1).reshape(-1, 4), (world - crate_pose[:, None, :3]).reshape(-1, 3)).reshape(N, k, 3)
                    dwell_inside[phase][n] &= ((local >= low) & (local <= high)).all(dim=(1, 2)) & (local[:, :, 2] >= floor_guard).all(dim=1)
                else:
                    dwell_inside[phase][n] &= (world[:, :, 2] > 0.62).all(dim=1)

    def sample_contacts(phase, step):
        global contact_error_max, contact_capacity_max
        rows = []
        for n in tools:
            for (b, key) in enumerate(contact_ids[n]):
                rows.append((n, key))
        rows.append(('crate', 'crate_ground'))
        for (n, key) in rows:
            sensor = scene[key]
            (force, point, normal, separation, count, start) = map(numpy, sensor.contact_view.get_normal_contact_data(dt=DT))
            force = force.reshape(-1)
            point = point.reshape(-1, 3)
            normal = normal.reshape(-1, 3)
            separation = separation.reshape(-1)
            count = count.reshape(N, -1)
            start = start.reshape(N, -1)
            assert count.shape[1] == 1
            capacity = float(count.sum() / len(force))
            contact_capacity_max = max(contact_capacity_max, capacity)
            aggregate = numpy(sensor.data.normal_force_matrix_w).reshape(N, -1, 3).sum(1)
            seps = []
            normal_force = []
            summed = np.zeros((N, 3))
            roll_damping = []
            for i in range(N):
                c = int(count[i, 0])
                if not c:
                    continue
                begin = int(start[i, 0])
                assert 0 <= begin and begin + c <= len(force)
                sl = slice(begin, begin + c)
                f = force[sl]
                nn = normal[sl]
                pp = point[sl]
                ss = separation[sl]
                assert np.isfinite(f).all() and np.isfinite(nn).all() and np.isfinite(ss).all()
                summed[i] = (f[:, None] * nn).sum(0)
                seps.extend(ss.tolist())
                normal_force.extend(f.tolist())
            err = float(abs(summed - aggregate).max())
            contact_error_max = max(contact_error_max, err)
            record = {'phase': phase, 'step': step, 'sensor': key, 'contacts': int(count.sum()), 'buffer_fraction': capacity, 'detailed_aggregate_max_error_N': err, 'min_mesh_separation_m': min(seps) if seps else None, 'max_sampled_physical_penetration_m': max(0.0, -min(seps)) if seps else None, 'max_sampled_skin_deflection_m': max((0.001 if n == 'crate' else 0.002) - min(seps), 0.0) if seps else None, 'nonzero_separation_seen': any((abs(v) > 1e-10 for v in seps)), 'normal_force_max_N': max(normal_force) if normal_force else None}
            contact_samples.append(record)
        print('CURRENT_CONTACT_MATERIAL_SAMPLE', phase, step, 'force_error', contact_error_max, 'buffer_fraction', contact_capacity_max, flush=True)
    # Every actual substep in the final second contributes to raw peaks and source-vertex bounds.
    baseline_samples = 0
    for step in range(TOTAL):
        flush_active_external_only()
        simulation.step(render=False)
        scene.update(DT)
        if step == START - 1:
            observe_pose('baseline', start=True)
        if step >= START:
            observe_pose('baseline')
            baseline_samples += 1
        if step in [START, START + DWELL // 4, START + DWELL // 2, START + 3 * DWELL // 4, TOTAL - 1]:
            sample_contacts('baseline', step)
        if step % DWELL == 0:
            probe = scene['phillips_screwdriver']
            cached_pose = probe.data.body_pose_w.torch.reshape(N, 7).clone()
            cached_velocity = probe.data.body_vel_w.torch.reshape(N, 6).clone()
            wp.synchronize_device(args.device)
            torch.cuda.synchronize(args.device)
            direct_pose = wp.to_torch(probe.root_view.get_transforms()).clone()
            direct_velocity = wp.to_torch(probe.root_view.get_velocities()).clone()
            wp.synchronize_device(args.device)
            torch.cuda.synchronize(args.device)
            print('NATIVE_CACHE_AUDIT', step, 'pose_max_diff', float((cached_pose - direct_pose).abs().max()), 'velocity_max_diff', float((cached_velocity - direct_velocity).abs().max()), flush=True)
            print('PHYSICS_STEP', step, 'PH2_all_env_angular', scene['phillips_screwdriver'].data.body_vel_w.torch.reshape(N, -1, 6)[:, :, 3:].norm(dim=-1).amax(dim=1).tolist(), flush=True)
        if step >= START:
            ground_support_sum['baseline'] += scene['crate_ground'].data.normal_force_matrix_w.torch.reshape(N, -1, 3).sum(dim=1)[:, 2]
            for name in ['crate', 'workbench']:
                v = scene[name].data.body_vel_w.torch.reshape(N, -1, 6)
                base_speeds[name] = torch.maximum(base_speeds.get(name, torch.zeros_like(v[:, :, :2])), torch.stack((v[:, :, :3].norm(dim=-1), v[:, :, 3:].norm(dim=-1)), dim=-1))
        for name in tools:
            force_links = contact_force_by_link(name)
            force = force_links.sum(dim=1)
            contacts[name] = torch.maximum(contacts[name], force.abs().amax(dim=1))
            if step >= START:
                support_sum[name] += force[:, 2]
                link_support['baseline'][name] += force_links[:, :, 2]
            if step >= START:
                v = scene[name].data.body_vel_w.torch.reshape(N, -1, 6)
                link_speeds[name] = torch.maximum(link_speeds.get(name, torch.zeros_like(v[:, :, :2])), torch.stack((v[:, :, :3].norm(dim=-1), v[:, :, 3:].norm(dim=-1)), dim=-1))
                speed[name] = torch.maximum(speed[name], v[:, :, :3].norm(dim=-1).amax(dim=1))
                angular[name] = torch.maximum(angular[name], v[:, :, 3:].norm(dim=-1).amax(dim=1))
    settled = scene.get_state(is_relative=True)
    assert all((torch.isfinite(t).all() for g in settled.values() for st in g.values() for t in st.values())), 'nonfinite state'
    per_env = [{'env': i, 'objects': {}} for i in range(N)]
    crate = scene['crate'].data.root_pose_w.torch
    (low, high) = map(lambda x: torch.tensor(x, device=args.device), boundary['containment_bounds_m'])
    for name in tools:
        asset = scene[name]
        poses = asset.data.body_pose_w.torch
        if poses.ndim == 2:
            poses = poses[:, None, :]
        inside = torch.ones(N, dtype=torch.bool, device=args.device)
        bounds = []
        for (body, corners) in local_boxes[name]:
            K = len(corners)
            index = asset.body_names.index(body)
            pose = poses[:, index]
            q = pose[:, None, 3:].expand(-1, K, -1).reshape(-1, 4)
            world = quat_apply(q, corners[None].expand(N, -1, -1).reshape(-1, 3)).reshape(N, K, 3) + pose[:, None, :3]
            if args.layout == 'container':
                inv = quat_inv(crate[:, 3:])[:, None, :].expand(-1, K, -1).reshape(-1, 4)
                local = quat_apply(inv, (world - crate[:, None, :3]).reshape(-1, 3)).reshape(N, K, 3)
                inside &= ((local >= low) & (local <= high)).all(dim=(1, 2)) & (local[:, :, 2] >= floor_guard).all(dim=1)
                bounds.append((body, local.amin(dim=1).tolist(), local.amax(dim=1).tolist()))
            else:
                inside &= (world[:, :, 2] > 0.62).all(dim=1)
        for i in range(N):
            per_env[i]['objects'][name] = {'mean_upward_target_support_n': float(support_sum[name][i] / DWELL), 'weight_n': weights[name], 'contact_peak_n': contacts[name][i].item(), 'linear_speed_last_second_max_m_s': speed[name][i].item(), 'angular_speed_last_second_max_rad_s': angular[name][i].item(), 'per_link_peak_linear_angular': dict(zip(asset.body_names, link_speeds[name][i].tolist())), 'final_body_vel': asset.data.body_vel_w.torch[i].tolist(), 'joints': {f: asset.data.__getattribute__(f).torch[i].tolist() for f in ['joint_pos', 'joint_vel']} if hasattr(asset.data, 'joint_pos') else {}, 'bounds': [(b, lo[i], hi[i]) for (b, lo, hi) in bounds], 'contained_or_supported': bool(inside[i]), 'pass': bool(inside[i] and contacts[name][i] > 0.0001 and (support_sum[name][i] / DWELL > 0.1 * weights[name]) and motion_window_pass([[speed[name][i].item(), angular[name][i].item()]], baseline_samples, DT))}
    native_stage_id = UsdUtils.StageCache.Get().GetId(stage).ToLongInt()
    native_sim = omni.physx.get_physx_simulation_interface()
    native_sleep_before_kick = {}
    for n in tools + ['crate', 'workbench']:
        paths = list(audit['assets'][n]['inspection']['rigid_bodies'])
        native_sleep_before_kick[n] = [[native_sim.is_sleeping(native_stage_id, PhysicsSchemaTools.sdfPathToInt('/World/envs/env_' + str(i) + '/' + n + raw.removeprefix('/RootNode'))) for raw in paths] for i in range(N)]
    print('NO_PASSIVE_BASELINE_FLUSH_COUNTS', external_flush_counts, 'NATIVE_ASLEEP_BODIES', {n: sum((sum(row) for row in values)) for (n, values) in native_sleep_before_kick.items()}, flush=True)
    assert not any(external_flush_counts.values()), 'unexpected passive submission'
    # The only perturbation is one physical force/torque impulse, never a pose or velocity write.
    pre_kick_poses = {n: scene[n].data.body_pose_w.torch[0].reshape(-1, 7).clone() for n in tools + ['crate']}
    pre_knurl_position = float(wrench.data.joint_pos.torch[0, knurl])
    pose_motion = {n: torch.zeros((), device=args.device) for n in tools + ['crate']}
    knurl_position_motion = torch.zeros((), device=args.device)
    baseline_ground_pass = support_window_pass((ground_support_sum['baseline'] / DWELL).tolist(), crate_weight, baseline_samples, DT)
    baseline_pass = baseline_ground_pass and all((o['pass'] for e in per_env for o in e['objects'].values())) and all((motion_window_pass(t.reshape(-1, 2).tolist(), baseline_samples, DT) for t in base_speeds.values()))
    Path(args.output.replace('.json', '.baseline.json')).write_text(json.dumps({'ground_support_pass': baseline_ground_pass, 'crate_ground_mean_upward_N': (ground_support_sum['baseline'] / DWELL).tolist(), 'crate_weight_N': crate_weight, 'physics': True, 'raw_velocity_containment_pass': all((o['contained_or_supported'] and o['linear_speed_last_second_max_m_s'] < 0.01 and (o['angular_speed_last_second_max_rad_s'] < 0.05) for e in per_env for o in e['objects'].values())), 'baseline_pass': baseline_pass, 'num_envs': N, 'dt_s': DT, 'steps': TOTAL, 'per_env': per_env}) + '\n')
    wake = {}
    decay = []
    for n in tools + ['crate']:
        f = torch.zeros((1, 1, 3), device=args.device)
        f[0, 0, 2] = 100 if n == 'crate' else 30
        t = torch.zeros_like(f)
        if n == 'phillips_screwdriver':
            t[0, 0, 0] = 0.0008
        f *= 0.001 / DT
        t *= 0.001 / DT
        scene[n].instantaneous_wrench_composer.add_forces_and_torques_index(f, t, body_ids=[0], env_ids=torch.tensor([0], device=args.device), is_global=True)
    torque = torch.zeros((1, 1, 3), device=args.device)
    torque[0, 0, 1] = 0.05 * 0.001 / DT
    wrench.instantaneous_wrench_composer.add_forces_and_torques_index(torch.zeros_like(torque), torque, body_ids=[wrench.body_names.index('knurl_01_obj_00')], env_ids=torch.tensor([0], device=args.device), is_global=True)
    for n in tools + ['crate']:
        (f, t, g) = scene[n].instantaneous_wrench_composer.get_forces_and_torques()
        ff = f.numpy()
        tt = t.numpy()
        print('ACTUAL_FORCE_BUFFER_BEFORE_FLUSH', n, 'force_env0', ff[:1].tolist(), 'torque_env0', tt[:1].tolist(), 'remaining_env_max_abs_force', float(abs(ff[1:]).max()), 'remaining_env_max_abs_torque', float(abs(tt[1:]).max()), 'global', g, flush=True)
        assert not ff[1:].any() and (not tt[1:].any()), ('force leaked before native write', n)
    flush_active_external_only()
    simulation.step(render=False)
    scene.update(DT)
    for n in tools + ['crate']:
        v = scene[n].data.body_vel_w.torch[0].reshape(-1, 6)
        wake[n] = {'peak_linear_m_s': float(v[:, :3].norm(dim=-1).amax()), 'peak_angular_rad_s': float(v[:, 3:].norm(dim=-1).amax())}
    wake['knurl_joint_velocity_rad_s'] = float(wrench.data.joint_vel.torch[0, knurl])
    print('IMPULSE_WAKE', wake, flush=True)
    wake_pass = all((wake[n]['peak_linear_m_s'] > 0.01 for n in tools)) and wake['crate']['peak_linear_m_s'] > 0.005 and (abs(wake['knurl_joint_velocity_rad_s']) > 0.05)
    post = {n: torch.zeros((N, 2), device=args.device) for n in tools}
    post_base = {}
    post_link_speeds = {}
    post_samples = 0
    for step in range(TOTAL):
        flush_active_external_only()
        simulation.step(render=False)
        scene.update(DT)
        if step == START - 1:
            observe_pose('post', start=True)
        if step >= START:
            observe_pose('post')
            post_samples += 1
        if step in [START, START + DWELL // 4, START + DWELL // 2, START + 3 * DWELL // 4, TOTAL - 1]:
            sample_contacts('post', step)
        for n in tools + ['crate']:
            pose_motion[n] = torch.maximum(pose_motion[n], (scene[n].data.body_pose_w.torch[0].reshape(-1, 7)[:, :3] - pre_kick_poses[n][:, :3]).norm(dim=-1).amax())
        knurl_position_motion = torch.maximum(knurl_position_motion, abs(wrench.data.joint_pos.torch[0, knurl] - pre_knurl_position))
        if step in [0, 1, 4, 9, 49, 199, 999, 2999, 3999, 7999, START - 1, 11999]:
            decay.append({'step': step, 'knurl_joint_velocity_rad_s': float(wrench.data.joint_vel.torch[0, knurl]), 'screwdriver_angular_rad_s': float(scene['phillips_screwdriver'].data.body_vel_w.torch[0].reshape(-1, 6)[:, 3:].norm(dim=-1).amax())})
        if step >= START:
            ground_support_sum['post'] += scene['crate_ground'].data.normal_force_matrix_w.torch.reshape(N, -1, 3).sum(dim=1)[:, 2]
            for n in ['crate', 'workbench']:
                v = scene[n].data.body_vel_w.torch.reshape(N, -1, 6)
                post_base[n] = torch.maximum(post_base.get(n, torch.zeros_like(v[:, :, :2])), torch.stack((v[:, :, :3].norm(dim=-1), v[:, :, 3:].norm(dim=-1)), dim=-1))
            for n in tools:
                force_links = contact_force_by_link(n)
                post_support[n] += force_links.sum(dim=1)[:, 2]
                link_support['post'][n] += force_links[:, :, 2]
                v = scene[n].data.body_vel_w.torch.reshape(N, -1, 6)
                rates = torch.stack((v[:, :, :3].norm(dim=-1), v[:, :, 3:].norm(dim=-1)), dim=-1)
                post_link_speeds[n] = torch.maximum(post_link_speeds.get(n, torch.zeros_like(rates)), rates)
                post[n] = torch.maximum(post[n], torch.stack((v[:, :, :3].norm(dim=-1).amax(dim=1), v[:, :, 3:].norm(dim=-1).amax(dim=1)), dim=1))
        if step % DWELL == 0:
            print('POST_IMPULSE_STEP', step, flush=True)
    crate_after = scene['crate'].data.root_pose_w.torch
    post_inside = {}
    post_bounds = {n: [] for n in tools}
    for n in tools:
        asset = scene[n]
        poses = asset.data.body_pose_w.torch
        if poses.ndim == 2:
            poses = poses[:, None, :]
        inside = torch.ones(N, dtype=torch.bool, device=args.device)
        for (body, points) in local_boxes[n]:
            count = len(points)
            pose = poses[:, asset.body_names.index(body)]
            world = quat_apply(pose[:, None, 3:].expand(-1, count, -1).reshape(-1, 4), points[None].expand(N, -1, -1).reshape(-1, 3)).reshape(N, count, 3) + pose[:, None, :3]
            if args.layout == 'container':
                local = quat_apply(quat_inv(crate_after[:, 3:])[:, None, :].expand(-1, count, -1).reshape(-1, 4), (world - crate_after[:, None, :3]).reshape(-1, 3)).reshape(N, count, 3)
                inside &= ((local >= low) & (local <= high)).all(dim=(1, 2)) & (local[:, :, 2] >= floor_guard).all(dim=1)
                post_bounds[n].append((body, local.amin(dim=1).tolist(), local.amax(dim=1).tolist()))
            else:
                inside &= (world[:, :, 2] > 0.62).all(dim=1)
        post_inside[n] = inside
    for e in per_env:
        for n in tools:
            e['objects'][n].update(post_impulse_mean_upward_target_support_n=float(post_support[n][e['env']] / DWELL), post_impulse_last_second_linear_angular=post[n][e['env']].tolist(), post_impulse_bounds=[(body, lo[e['env']], hi[e['env']]) for (body, lo, hi) in post_bounds[n]], post_impulse_per_link_peak_linear_angular=dict(zip(scene[n].body_names, post_link_speeds[n][e['env']].tolist())), post_impulse_final_body_pose_w=scene[n].data.body_pose_w.torch[e['env']].tolist(), post_impulse_final_body_vel_w=scene[n].data.body_vel_w.torch[e['env']].tolist(), post_impulse_final_joint_state={k: getattr(scene[n].data, k).torch[e['env']].tolist() for k in ['joint_pos', 'joint_vel']} if hasattr(scene[n].data, 'joint_pos') else {}, post_impulse_contained_or_supported=bool(post_inside[n][e['env']]))
    pose_motion = {n: float(v) for (n, v) in pose_motion.items()}
    knurl_position_motion = float(knurl_position_motion)
    wake['actual_max_position_displacement_m'] = pose_motion
    wake['actual_max_knurl_position_change_rad'] = knurl_position_motion
    wake_pass = bool(wake_pass and all((d > 1e-06 for d in pose_motion.values())) and (knurl_position_motion > 0.0001))
    post_ground_pass = support_window_pass((ground_support_sum['post'] / DWELL).tolist(), crate_weight, post_samples, DT)
    post_pass = post_ground_pass and all((bool((post[n][:, 0] < 0.01).all() and (post[n][:, 1] < 0.05).all() and post_inside[n].all() and (post_support[n] / DWELL > 0.1 * weights[n]).all()) for n in tools)) and all((motion_window_pass(t.reshape(-1, 2).tolist(), post_samples, DT) for t in post_base.values())) and all((motion_window_pass(t.tolist(), post_samples, DT) for t in post.values()))
    print('IMPULSE_DECAY', decay, 'PASS', post_pass, flush=True)
    settled = scene.get_state(is_relative=True)
    assert all((torch.isfinite(t).all() for g in settled.values() for st in g.values() for t in st.values()))
    # Native selective reset may change env0 only; all other state tensors must be bit-identical.
    selected = {k: {n: {f: t[:1].clone() for (f, t) in state.items()} for (n, state) in group.items()} for (k, group) in initial.items()}
    scene.reset_to(selected, env_ids=torch.tensor([0], device=args.device), is_relative=True)
    reset = scene.get_state(is_relative=True)
    for (kind, group) in settled.items():
        for (name, state) in group.items():
            for (field, tensor) in state.items():
                assert torch.equal(reset[kind][name][field][1:], tensor[1:]), (name, field, 'reset leaked')
                assert torch.allclose(reset[kind][name][field][:1], initial[kind][name][field][:1]), (name, field, 'env0 not restored')
    dwell_strict_pass = all((bool(v.all()) for phase in dwell_inside.values() for v in phase.values()))
    contact_measurement_pass = contact_error_max < 0.02 and contact_capacity_max < 0.9
    passed = baseline_pass and wake_pass and post_pass and dwell_strict_pass and contact_measurement_pass
    report = {'composed_actor_solver_iterations': actor_solver_iterations, 'solver_readback_scope': 'Effective USD rigid/root attributes after physics initialization; native tensor API has no solver-count getter', 'ground_support_pass': baseline_ground_pass and post_ground_pass, 'crate_weight_N': crate_weight, 'crate_ground_mean_upward_N': {phase: (v / DWELL).tolist() for phase, v in ground_support_sum.items()}, 'pose_observer': {phase: {n: {'body_names': scene[n].body_names, **{k: v.tolist() for (k, v) in values.items()}} for (n, values) in group.items()} for (phase, group) in observation.items()}, 'strict_dwell_containment': {phase: {n: v.tolist() for (n, v) in group.items()} for (phase, group) in dwell_inside.items()}, 'strict_dwell_containment_pass': dwell_strict_pass, 'detailed_contact_samples': contact_samples, 'contact_measurement_pass': contact_measurement_pass, 'contact_reference_scope': 'Sampled actual native tensors; raw motion and source-vertex containment observed at every substep of final1s. No identified hardware contact law.', 'selected_material_authored': material_audit, 'selected_material_native': native_material, 'base_post_peak_linear_angular': {n: t.tolist() for (n, t) in post_base.items()}, 'render_during_stepping': False, 'source_head': args.source_head, 'support_contact_model': args.contact_model or config['runtime'].get('support_contact_model', 'baseline'), 'source_manifest': {str(path.relative_to(project)): hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(project.glob('configs/*.json'))}, 'native_scene_attributes': native_scene_attributes, 'native_body_properties': native_body_properties, 'native_joint_properties': native_joint_properties, 'per_link_target_support': {phase: {n: {'contact_body_names': contact_body_names[n], 'mean_upward_N': (v / DWELL).tolist()} for n, v in group.items()} for phase, group in link_support.items()}, 'gpu_collision_stack_size_bytes': config['runtime']['gpu_collision_stack_size_bytes'], 'capacity_basis': '512MiB reserved for additional128 mallet hulls/env, not a force/contact criterion change; reject any overflow warning', 'geometry_profile_sha256': model['usd_sha256'], 'post_impulse_steps': TOTAL, 'post_impulse_dwell_steps': DWELL, 'motion_window_samples': {'baseline': baseline_samples, 'post': post_samples}, 'baseline_pass': baseline_pass, 'acceptance_scope': '100env scene-only when num_envs=100; no robot collection claim', 'friction_correlation_distance_m': config['runtime']['friction_correlation_distance_m'], 'arena_automatic_contact_activation': False, 'sleep_threshold_edits': expected_sleep is not None, 'automatic_sleep_attributes': automatic_sleep_attributes, 'forced_sleep_calls': False, 'wake_evidence_scope': 'Real force/torque and displacement response from rest; no sleep-transition claim when automatic deactivation is disabled', 'manual_contact_report_api_threshold': 0, 'passive_submission_mode': 'No baseline/post joint-target or effort flush; real external composers flushed once only. Native source drives unchanged.', 'external_flush_counts': external_flush_counts, 'native_drive_properties': native_drive_properties, 'native_sleep_before_kick': native_sleep_before_kick, 'sleep_query_scope': 'Rigid-body API samples only; articulation links do not have individual sleep states. These flags do not waive raw velocity gates', 'wake_counter': 'not exposed by pinned public tensor API; native is_sleeping sampled', 'contact_validation': 'Every rigid link sensed separately, signed upward target support throughout final1s averaged>.1weight; full-mesh floor guard. Vel/dwell unchanged.', 'floor_guard_body_local_m': floor_guard, 'layout': args.layout, 'env_spacing_m': config['runtime']['env_spacing_m'], 'env_origins': scene.env_origins.tolist(), 'num_envs': N, 'steps': 2 * TOTAL + 1, 'dt_s': DT, 'baseline_steps': TOTAL, 'velocity_dwell_steps': DWELL, 'impulse_wake': wake, 'impulse_decay': decay, 'wake_pass': wake_pass, 'post_impulse_settling_pass': post_pass, 'physics': True, 'policy_completion': False, 'base_link_peak_linear_angular': {n: dict(zip(scene[n].body_names, t.amax(dim=0).tolist())) for (n, t) in base_speeds.items()}, 'reset_isolation': True, 'pass': passed, 'acceptance_pass': passed and N == 100, 'per_env': per_env}
    Path(args.output).write_text(json.dumps(report, indent=2) + '\n')
    print('RESULT', json.dumps({k: report[k] for k in ['pass', 'num_envs', 'dt_s', 'steps', 'wake_pass', 'post_impulse_settling_pass', 'strict_dwell_containment_pass', 'ground_support_pass', 'reset_isolation']}), flush=True)
    assert passed, 'Physics acceptance failed; inspect per-env JSON'
except BaseException:
    traceback.print_exc()
    raise
finally:
    faulthandler.cancel_dump_traceback_later()
    app.close(exit_code=0 if sys.exc_info()[0] is None else 1)
