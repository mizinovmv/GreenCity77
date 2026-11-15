"""Free-flight torque witness for inertia frames; diagnostic only, never acceptance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys


def main():
    from isaaclab.app import AppLauncher
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cache', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--source-head', required=True)
    AppLauncher.add_app_launcher_args(parser)
    args = parser.parse_args()
    args.multi_gpu = False
    Path(args.output + '.native.pid').write_text(str(os.getpid()))
    app = AppLauncher(args).app
    try:
        import numpy as np
        import warp as wp
        import omni.physics.tensors as tensors
        from scipy.spatial.transform import Rotation
        from pxr import Gf, Usd, UsdGeom, UsdPhysics, PhysxSchema
        import isaaclab.sim as sim
        from isaaclab.scene import InteractiveScene, InteractiveSceneCfg
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from scenes.green_factory import make_scene, simulation_configuration
        from isaaclab_arena.utils.pose import Pose
        dt = .0005
        cfg = simulation_configuration(args.device)
        cfg.gravity = (0., 0., 0.)  # Initial diagnostic setup; no supports or contacts.
        simulation = sim.SimulationContext(cfg)
        stage = sim.get_current_stage()
        source = Usd.Stage.Open(str(Path(args.cache) / 'arena/adjustable_wrench.usda'))
        source.GetDefaultPrim().GetVariantSets().GetVariantSet('PhysX').SetVariantSelection('Enabled')
        specimens = [('canonical', [2., 3., 4.], [.01, -.02, .03],
                      Rotation.from_euler('z', 30, degrees=True).as_quat(), 1.)]
        for name in ('jaw', 'knurl'):
            path = f'/Asset/Geometry/{name}_01_obj_00/{name}_01_mesh_00'
            mass = UsdPhysics.MassAPI(source.GetPrimAtPath(path))
            q = mass.GetPrincipalAxesAttr().Get()
            specimens.append((name, list(mass.GetDiagonalInertiaAttr().Get()),
                              list(mass.GetCenterOfMassAttr().Get()),
                              [*q.GetImaginary(), q.GetReal()], mass.GetMassAttr().Get()))
        bodies = []
        # Same physical mass tensor on rigid prim vs identity child collision prim.
        # Three independent torque directions; all start at rest, no velocity writes.
        for name, diagonal, com, q_B_P, mass in specimens:
            for location in ('body', 'child'):
                for axis in range(3):
                    path = f'/World/probe_{len(bodies):02d}'
                    body = UsdGeom.Xform.Define(stage, path)
                    body.AddTranslateOp().Set(Gf.Vec3d(len(bodies) * 2., 0., 5.))
                    q_W_B = Rotation.from_euler('xyz', [17, -13, 23], degrees=True).as_quat()
                    body.AddOrientOp().Set(Gf.Quatf(float(q_W_B[3]), Gf.Vec3f(*q_W_B[:3])))
                    UsdPhysics.RigidBodyAPI.Apply(body.GetPrim())
                    physx = PhysxSchema.PhysxRigidBodyAPI.Apply(body.GetPrim())
                    physx.CreateAngularDampingAttr(0.)
                    physx.CreateLinearDampingAttr(0.)
                    physx.CreateSleepThresholdAttr(0.)
                    child = UsdGeom.Cube.Define(stage, path + '/shape')
                    child.CreateSizeAttr(.1)
                    UsdPhysics.CollisionAPI.Apply(child.GetPrim())
                    props = UsdPhysics.MassAPI.Apply(body.GetPrim() if location == 'body' else child.GetPrim())
                    props.CreateMassAttr(mass)
                    props.CreateDiagonalInertiaAttr(Gf.Vec3f(*diagonal))
                    props.CreateCenterOfMassAttr(Gf.Vec3f(*com))
                    props.CreatePrincipalAxesAttr(Gf.Quatf(float(q_B_P[3]), Gf.Vec3f(*q_B_P[:3])))
                    bodies.append(dict(path=path, name=name, location=location, axis=axis,
                                       diagonal=diagonal, com=com, q_B_P=list(q_B_P), mass=mass))
        description = make_scene(args.cache)
        wrench = description.assets['adjustable_wrench']
        wrench.set_initial_pose(Pose(position_xyz=(0., 5., 5.)))
        scene_cfg = InteractiveSceneCfg(num_envs=1, env_spacing=25., replicate_physics=False)
        scene_cfg.adjustable_wrench = wrench.object_cfg
        scene = InteractiveScene(scene_cfg)
        source_mass = {}
        for prim in Usd.PrimRange(stage.GetPseudoRoot(), Usd.TraverseInstanceProxies()):
            if '/adjustable_wrench/' in str(prim.GetPath()) and prim.HasAPI(UsdPhysics.MassAPI):
                mass = UsdPhysics.MassAPI(prim)
                q = mass.GetPrincipalAxesAttr().Get()
                source_mass[str(prim.GetPath())] = dict(
                    mass=mass.GetMassAttr().Get(), com=list(mass.GetCenterOfMassAttr().Get()),
                    diagonal=list(mass.GetDiagonalInertiaAttr().Get()),
                    q_B_P=[*q.GetImaginary(), q.GetReal()],
                    local_transform=str(UsdGeom.Xformable(prim).GetLocalTransformation()))
        stage.Export(args.output + '.stage.usda')  # Outside Git, composed pre-start authoring witness.
        simulation.reset()
        native = tensors.create_simulation_view('warp')
        rigid = native.create_rigid_body_view('/World/probe_*')
        assembly = native.create_articulation_view('/World/envs/env_0/adjustable_wrench')
        print('VIEW_COUNTS', rigid.count, assembly.count, flush=True)
        assert rigid.count == len(bodies) and assembly.count == 1
        paths = list(rigid.prim_paths)
        bodies = [next(b for b in bodies if b['path'] == p) for p in paths]
        def array(value):
            return value.numpy().copy() if hasattr(value, 'numpy') else np.array(value, copy=True)
        def properties(view):
            return {getter: array(getattr(view, getter)()).tolist()
                    for getter in ('get_masses', 'get_coms', 'get_inertias')}
        def state():
            return {'rigid_pose': array(rigid.get_transforms()).tolist(),
                    'rigid_velocity': array(rigid.get_velocities()).tolist(),
                    'assembly_pose': array(assembly.get_link_transforms())[0].tolist(),
                    'assembly_velocity': array(assembly.get_link_velocities())[0].tolist()}
        torques = np.zeros((len(bodies), 3), dtype=np.float32)
        for i, body in enumerate(bodies):
            torques[i, body['axis']] = min(body['diagonal']) * .01 / dt
        assembly_torque = np.array([[[1.e-6, 2.e-6, -1.e-6]] * assembly.max_links], dtype=np.float32)
        output = dict(acceptance_pass=False, source_head=args.source_head, dt=dt,
                      script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      source_sha256={p: hashlib.sha256((Path(__file__).resolve().parents[1] / p).read_bytes()).hexdigest()
                                     for p in ('scenes/green_factory.py', 'scripts/diagnose_inertia_frames.py',
                                               'configs/green_factory_collect.json',
                                               'configs/factory_asset_sources.generated.json')},
                      setup='zero gravity; separated diagnostic bodies; original wrench free flight; '
                            'initial construction only; no pose/velocity writes during measurement',
                      bodies=bodies, rigid_paths=paths, assembly_paths=assembly.link_paths,
                      source_mass=source_mass,
                      rigid_native=properties(rigid), assembly_native=properties(assembly),
                      torque_W=torques.tolist(), assembly_torque_W=assembly_torque[0].tolist(),
                      states=[state()])
        # One physical torque impulse, then free coasting; no force persists unrecorded.
        rigid.apply_forces_and_torques_at_position(None, wp.array(torques, dtype=wp.float32, device=args.device), None,
                                                  wp.array(np.arange(rigid.count), dtype=wp.uint32, device=args.device), True)
        assembly.apply_forces_and_torques_at_position(None, wp.array(assembly_torque, dtype=wp.float32, device=args.device), None,
                                                     wp.array([0], dtype=wp.uint32, device=args.device), True)
        for step in range(21):
            simulation.step(render=False)
            output['states'].append(state())
        Path(args.output).write_text(json.dumps(output, indent=2) + '\n')
        print('INERTIA_WITNESS_COMPLETE acceptance_pass=False', flush=True)
    except BaseException:
        import traceback
        traceback.print_exc()
        raise
    finally:
        app.close(exit_code=0 if sys.exc_info()[0] is None else 1)


if __name__ == '__main__':
    main()
