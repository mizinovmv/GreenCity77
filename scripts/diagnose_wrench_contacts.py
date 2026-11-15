"""Observe one authored wrench and bench at every substep; never acceptance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys


def replace_support(stage, mesh, top_points, height):
    """Construct a diagnostic flat collider on the SAME bench rigid body before reset."""
    import numpy as np
    from pxr import Gf, PhysxSchema, UsdGeom, UsdPhysics, UsdShade
    points = np.asarray(top_points)
    assert np.ptp(points[:, 2]) < 1e-7
    low, high = points.min(0), points.max(0)
    parent = mesh.GetParent()
    assert parent.HasAPI(UsdPhysics.RigidBodyAPI)
    material, _ = UsdShade.MaterialBindingAPI(mesh).ComputeBoundMaterial(materialPurpose='physics')
    assert material
    cube = UsdGeom.Cube.Define(stage, str(parent.GetPath()) + '/diagnostic_flat_support')
    cube.CreateSizeAttr(1.)
    cube.AddTranslateOp().Set(Gf.Vec3d(float((low[0] + high[0]) / 2),
                                     float((low[1] + high[1]) / 2), float(height - .01)))
    cube.AddScaleOp().Set(Gf.Vec3d(float(high[0] - low[0]), float(high[1] - low[1]), .02))
    UsdPhysics.CollisionAPI.Apply(cube.GetPrim())
    original = PhysxSchema.PhysxCollisionAPI(mesh)
    flat = PhysxSchema.PhysxCollisionAPI.Apply(cube.GetPrim())
    flat.CreateContactOffsetAttr(original.GetContactOffsetAttr().Get())
    flat.CreateRestOffsetAttr(original.GetRestOffsetAttr().Get())
    UsdShade.MaterialBindingAPI.Apply(cube.GetPrim()).Bind(material, materialPurpose='physics')
    UsdPhysics.CollisionAPI(mesh).CreateCollisionEnabledAttr(False)
    return cube.GetPrim()


def main():
    from isaaclab.app import AppLauncher
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--contact-model', choices=['baseline', 'support-min-candidate'], default=None)
    parser.add_argument('--cache', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-head', required=True)
    parser.add_argument('--support', choices=['authored', 'analytic'], default='authored')
    parser.add_argument('--matched-surface', help='Authored run metadata; required for analytic negative control')
    parser.add_argument('--diagnostic-min-friction-mix', action='store_true',
                        help='Analytic control only: change pair mixing, preserve source coefficients')
    parser.set_defaults(num_envs=1, only_wrench=True)
    AppLauncher.add_app_launcher_args(parser)
    args = parser.parse_args()
    args.multi_gpu = False
    Path(args.output + '.native.pid').write_text(str(os.getpid()))
    app = AppLauncher(args).app
    try:
        import numpy as np
        from scipy.spatial.transform import Rotation
        import torch
        import isaaclab.sim as sim
        from isaaclab.scene import InteractiveScene, InteractiveSceneCfg
        from isaaclab.sensors import ContactSensorCfg
        from pxr import Gf, PhysxSchema, UsdGeom, UsdPhysics, UsdShade
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from scenes.green_factory import make_scene, simulation_configuration
        project = Path(__file__).resolve().parents[1]
        config = json.loads((project / 'configs/green_factory_collect.json').read_text())
        audit = json.loads((project / 'configs/factory_asset_sources.generated.json').read_text())
        description = make_scene(args.cache, contact_model=args.contact_model)
        tools = ['adjustable_wrench'] if args.only_wrench else config['task']['objects']
        # Initial construction only: env0 matches the accepted 100-env grid's origin.
        shift = {1: (112.5, -112.5, 0), 2: (100, -112.5, 0), 100: (0, 0, 0)}[args.num_envs]
        cfg = InteractiveSceneCfg(num_envs=args.num_envs, env_spacing=25., replicate_physics=False)
        for name, item in description.assets.items():
            if name in config['task']['objects'] and name not in tools:
                continue
            if item.initial_pose is not None:
                item.set_initial_pose(item.initial_pose.translate(shift))
            setattr(cfg, name, item.object_cfg)
        filter_paths = ['{ENV_REGEX_NS}/workbench' + raw.removeprefix('/RootNode')
                        for raw in audit['assets']['workbench']['inspection']['rigid_bodies']]
        filter_paths += ['{ENV_REGEX_NS}/crate' + raw.removeprefix('/RootNode')
                         for raw in audit['assets']['crate']['inspection']['rigid_bodies']]
        filter_paths += ['{ENV_REGEX_NS}/floor/geometry/mesh']
        sensors = {}
        for name in tools:
            sensors[name] = []
            for index, raw in enumerate(audit['assets'][name]['inspection']['rigid_bodies']):
                key = f'contact_{name}_{index}'
                sensors[name].append(key)
                setattr(cfg, key, ContactSensorCfg(
                    prim_path='{ENV_REGEX_NS}/' + name + raw.removeprefix('/RootNode'),
                    filter_prim_paths_expr=filter_paths,
                    update_period=0., track_contact_points=True, max_contact_data_count_per_prim=512))
        simulation = sim.SimulationContext(simulation_configuration(args.device))
        scene = InteractiveScene(cfg)
        stage = sim.get_current_stage()
        mesh = stage.GetPrimAtPath('/World/envs/env_0/workbench/Geometry/table_01_obj_00/table_01_mesh_00')
        source_mesh = UsdGeom.Mesh(mesh)
        # Independently inspected source face, not fitted to the motion trace.
        face_index = 186824
        counts = list(source_mesh.GetFaceVertexCountsAttr().Get())
        start = sum(counts[:face_index])
        indices = list(source_mesh.GetFaceVertexIndicesAttr().Get())[start:start + counts[face_index]]
        top_points = np.asarray(source_mesh.GetPointsAttr().Get())[indices]
        assert np.ptp(top_points[:, 2]) < 1e-7 and abs(top_points[0, 2] - .668312668800354) < 1e-7
        source_height = float(top_points[0, 2])
        control = {'kind': args.support, 'diagnostic_only': True, 'source_top_face': face_index,
                   'source_top_points_local_m': top_points.tolist(), 'source_height_m': source_height}
        active_support = mesh
        if args.support == 'analytic':
            assert args.matched_surface, 'analytic control requires measured authored surface'
            certificate = json.loads(Path(args.matched_surface).read_text())
            assert certificate['support_control']['kind'] == 'authored'
            surface = certificate['support_control']['native_sdf_surface_local_m']
            heights = np.asarray(surface)[:, 2]
            assert np.ptp(heights) < 2e-5, 'authored SDF is not flat enough for matched control'
            height = float(np.median(heights))
            active_support = replace_support(stage, mesh, top_points, height)
            control.update(matched_metadata_sha256=hashlib.sha256(Path(args.matched_surface).read_bytes()).hexdigest(),
                           analytic_height_m=height, authored_surface_range_m=float(np.ptp(heights)))
        if args.diagnostic_min_friction_mix:
            assert args.support == 'analytic', 'material mixing ablation is diagnostic-only'
            material, _ = UsdShade.MaterialBindingAPI(active_support).ComputeBoundMaterial(materialPurpose='physics')
            material_api = PhysxSchema.PhysxMaterialAPI.Apply(material.GetPrim())
            assert material_api.GetFrictionCombineModeAttr().Get() == 'average'
            material_api.CreateFrictionCombineModeAttr('min')
            control['diagnostic_friction_mix'] = 'min'
        for prim in stage.Traverse():
            if prim.HasAPI(UsdPhysics.RigidBodyAPI) and any('/' + name + '/' in str(prim.GetPath()) for name in tools):
                PhysxSchema.PhysxContactReportAPI.Apply(prim).CreateThresholdAttr(0.)
        simulation.reset()
        dt = config['runtime']['physics_dt_s']
        scene.update(dt)
        origin = scene.env_origins[0] + torch.tensor(shift, device=args.device)
        assert torch.equal(origin, torch.tensor([112.5, -112.5, 0.], device=args.device)), origin
        wrench = scene['adjustable_wrench']
        view = wrench.root_view

        def array(value):
            return value.numpy().copy()

        import omni.physx
        import omni.physics.tensors as tensors
        import warp as wp
        transform = UsdGeom.XformCache().GetLocalToWorldTransform(mesh)
        # Fixed grid covers the complete initial wrench footprint, below its initial geometry.
        sample = np.array([[x, y, source_height] for x in np.linspace(-.17, .17, 5)
                           for y in np.linspace(-.09, .09, 5)], dtype=np.float32)
        if args.support == 'authored':
            sdf_sim = tensors.create_simulation_view('warp')
            sdf = sdf_sim.create_sdf_shape_view(str(mesh.GetPath()), len(sample))
            assert sdf.count == 1
            for _ in range(4):
                values = array(sdf.get_sdf_and_gradients(wp.array(sample[None], device=args.device)))[0]
                # Installed TACSL caller uses gradient xyz, distance last (api.py prose differs).
                assert np.all(values[:, 2] > .99), 'SDF surface normal is not vertical'
                sample[:, 2] -= values[:, 3] / values[:, 2]
            control['native_sdf_surface_local_m'] = sample.tolist()
            control['native_sdf_final_gradient_xyz_distance'] = array(sdf.get_sdf_and_gradients(
                wp.array(sample[None], device=args.device)))[0].tolist()
        else:
            sample[:, 2] = control['analytic_height_m']
        query = omni.physx.get_physx_scene_query_interface()
        rays = []
        for point in sample:
            world = transform.Transform(Gf.Vec3d(*map(float, point)))
            hit = query.raycast_closest((world[0], world[1], world[2] + .003), (0., 0., -1.), .01)
            rays.append({k: list(v) if k in ['position', 'normal'] else v for k, v in hit.items()})
        control['native_raycast'] = rays
        control['active_collider'] = str(active_support.GetPath())
        control['bench_colliders_enabled'] = {str(p.GetPath()): UsdPhysics.CollisionAPI(p).GetCollisionEnabledAttr().Get()
            for p in stage.Traverse() if '/workbench/' in str(p.GetPath()) and p.HasAPI(UsdPhysics.CollisionAPI)}
        control['initial_wrench_transforms'] = array(view.get_link_transforms()).tolist()
        control['initial_wrench_velocities'] = array(view.get_link_velocities()).tolist()
        control['native_shapes'] = {}
        for name in ['adjustable_wrench', 'workbench']:
            native = scene[name].root_view
            control['native_shapes'][name] = {g: array(getattr(native, g)()).tolist() for g in (
                'get_material_properties', 'get_contact_offsets', 'get_rest_offsets', 'get_masses', 'get_inertias', 'get_coms')}
        control['physics_materials'] = {str(p.GetPath()): {a.GetName(): str(a.Get()) for a in p.GetAttributes()
            if a.GetName().startswith(('physics:', 'physx'))} for p in stage.Traverse()
            if p.HasAPI(UsdPhysics.MaterialAPI) and any('/' + n + '/' in str(p.GetPath())
            for n in ['workbench', 'adjustable_wrench'])}
        control['support_collider_bindings'] = {str(p.GetPath()): str(UsdShade.MaterialBindingAPI(p).ComputeBoundMaterial(materialPurpose='physics')[0].GetPath())
            for p in stage.Traverse() if p.HasAPI(UsdPhysics.CollisionAPI)
            and any('/' + n + '/' in str(p.GetPath()) for n in ['workbench', 'crate'])}
        control['physics_binding'] = str(UsdShade.MaterialBindingAPI(active_support).ComputeBoundMaterial(materialPurpose='physics')[0].GetPath())
        visual_points = []
        xforms = UsdGeom.XformCache()
        for prim in stage.Traverse():
            if '/adjustable_wrench/' in str(prim.GetPath()) and prim.IsA(UsdGeom.Mesh):
                matrix = xforms.GetLocalToWorldTransform(prim)
                visual_points.extend([list(matrix.Transform(Gf.Vec3d(*map(float, p))))
                                      for p in UsdGeom.Mesh(prim).GetPointsAttr().Get()])
        visual_points = np.asarray(visual_points)
        control['initial_visual_bounds_W_m'] = [visual_points.min(0).tolist(), visual_points.max(0).tolist()]
        support_world = transform.Transform(Gf.Vec3d(0., 0., float(sample[:, 2].mean())))
        control['initial_visual_support_gap_m'] = float(visual_points[:, 2].min() - support_world[2])
        properties = {getter: array(getattr(view, getter)()).tolist() for getter in (
            'get_masses', 'get_inertias', 'get_coms', 'get_dof_limits',
            'get_dof_friction_properties', 'get_dof_stiffnesses', 'get_dof_dampings',
            'get_dof_armatures', 'get_dof_max_forces', 'get_dof_max_velocities')}
        # Native inertia is COM-centred in rigid-prim axes, not principal axes.
        masses = np.asarray(properties['get_masses'])[0]
        inertias = np.asarray(properties['get_inertias'])[0].reshape(-1, 3, 3).transpose(0, 2, 1)
        com_local = np.asarray(properties['get_coms'])[0, :, :3]
        pairs = {}
        for key in sensors['adjustable_wrench']:
            contact = scene[key].contact_view
            pairs[key] = {'sensor_paths': contact.sensor_paths, 'filter_paths': contact.filter_paths}
        attrs = {str(p.GetPath()): {a.GetName(): str(a.Get()) for a in p.GetAttributes()
                 if a.GetName().startswith(('physics:', 'physx'))}
                 for p in stage.Traverse() if any('/' + n + '/' in str(p.GetPath())
                 for n in ['adjustable_wrench', 'workbench'])}
        paths = ['scenes/support_contact_model.py', 'scenes/green_factory.py', 'configs/green_factory_collect.json',
                 'configs/factory_asset_sources.generated.json',
                 'configs/factory_contact_profile.generated.usda', 'scripts/diagnose_wrench_contacts.py']
        metadata = {'acceptance_pass': False, 'source_head': args.source_head,
                    'support_control': control, 'contact_model': args.contact_model or config['runtime'].get('support_contact_model', 'baseline'),
                    'source_sha256': {p: hashlib.sha256((project / p).read_bytes()).hexdigest() for p in paths},
                    'dt_s': dt, 'steps': round(4 / dt), 'body_names': wrench.body_names,
                    'joint_names': wrench.joint_names, 'native': properties,
                    'pair_paths': pairs, 'composed_physics_attributes': attrs,
                    'source_inspection': audit['assets']['adjustable_wrench']['inspection'],
                    'units': 'SI; poses xyzw; impulses Ns world; inertia rigid-prim frame at COM; qdot rad/s or m/s',
                    'gpu_uuid': os.environ.get('CUDA_VISIBLE_DEVICES'),
                    'scene_attributes': {str(p.GetPath()): {a.GetName(): str(a.Get()) for a in p.GetAttributes()}
                                         for p in stage.Traverse() if p.IsA(UsdPhysics.Scene)}}
        Path(args.output).write_text(json.dumps(metadata, indent=2) + '\n')
        with open(args.output + '.jsonl', 'x') as stream:
            for step in range(round(4 / dt)):
                simulation.step(render=False)
                scene.update(dt)
                transforms = array(view.get_link_transforms())[0]
                velocity = array(view.get_link_velocities())[0]
                rotation = Rotation.from_quat(transforms[:, 3:]).as_matrix()
                com_W = transforms[:, :3] + np.einsum('nij,nj->ni', rotation, com_local)
                omega_B = np.einsum('nji,nj->ni', rotation, velocity[:, 3:])
                kinetic = .5 * masses * np.sum(velocity[:, :3] ** 2, axis=-1)
                kinetic += .5 * np.einsum('ni,nij,nj->n', omega_B, inertias, omega_B)
                record = {'step': step + 1, 'pose_W_xyzw': transforms.tolist(),
                          'com_W_m': com_W.tolist(), 'velocity_W': velocity.tolist(),
                          'q': array(view.get_dof_positions())[0].tolist(),
                          'qdot': array(view.get_dof_velocities())[0].tolist(),
                          'kinetic_J': kinetic.tolist(),
                          'potential_J': (masses * 9.81 * com_W[:, 2]).tolist(),
                          'support_pose': array(scene['workbench'].root_view.get_link_transforms())[0].tolist(),
                          'support_velocity': array(scene['workbench'].root_view.get_link_velocities())[0].tolist(),
                          'support_qdot': array(scene['workbench'].root_view.get_dof_velocities())[0].tolist(),
                          'contacts': {}}
                for key in sensors['adjustable_wrench']:
                    contact = scene[key].contact_view
                    # Copy before the next getter: normal/friction share count/start buffers.
                    normal, points, directions, separation, counts, starts = map(array, contact.get_normal_contact_data(dt=1.))
                    friction, anchors, fcounts, fstarts = map(array, contact.get_friction_contact_data(dt=1.))
                    normal_matrix = array(contact.get_normal_contact_force_matrix(dt=1.))[0]
                    friction_matrix = array(contact.get_friction_contact_force_matrix(dt=1.))[0]
                    item = {'normal_impulse_W': normal_matrix.tolist(),
                            'friction_impulse_W': friction_matrix.tolist(),
                            'net_normal_impulse_W': array(contact.get_net_normal_contact_forces(dt=1.)).tolist(),
                            'net_friction_impulse_W': array(contact.get_net_friction_contact_forces(dt=1.)).tolist(),
                            'pairs': []}
                    for pair in range(contact.filter_count):
                        count, start = int(counts[0, pair]), int(starts[0, pair])
                        fcount, fstart = int(fcounts[0, pair]), int(fstarts[0, pair])
                        assert start + count <= len(normal) and fstart + fcount <= len(friction)
                        if count or fcount:
                            item['pairs'].append({'filter': pair,
                                'normal_Ns': normal[start:start + count].tolist(),
                                'point_W_m': points[start:start + count].tolist(),
                                'normal_W': directions[start:start + count].tolist(),
                                'separation_m': separation[start:start + count].tolist(),
                                'friction_Ns_W': friction[fstart:fstart + fcount].tolist(),
                                'anchor_W_m': anchors[fstart:fstart + fcount].tolist()})
                    record['contacts'][key] = item
                stream.write(json.dumps(record, separators=(',', ':')) + '\n')
                if (step + 1) % 1000 == 0:
                    stream.flush()
                    print('CONTACT_STEP', step + 1, flush=True)
        print('CONTACT_OBSERVATION_COMPLETE acceptance_pass=False', flush=True)
    except BaseException:
        import traceback
        traceback.print_exc()
        raise
    finally:
        app.close(exit_code=0 if sys.exc_info()[0] is None else 1)


if __name__ == '__main__':
    main()
