"""Two-env diagnostic setup and joint actuation; never walking or collection success."""
import argparse
import hashlib
import math
import json
from pathlib import Path
from types import SimpleNamespace
from isaaclab.app import AppLauncher

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--cache', required=True)
parser.add_argument('--output', required=True)
parser.add_argument('--steps', type=int, default=90)
parser.add_argument('--mode', choices=['standing', 'arm', 'finger', 'full', 'palm'], default='full')
parser.add_argument('--finger-damping', type=float, choices=[.2,.01,.005], default=.2)
parser.add_argument('--finger-speed', type=float, choices=[1.,4.], default=1.)
parser.add_argument('--finger-armature-scale', type=float, choices=[0.,1.,4.], default=0.)
parser.add_argument('--drive-reference', help='Pinned r21 native mass-matrix audit; required for rotor assumption')
parser.add_argument('--tool-y', type=float, choices=[.22,.37], default=.22,
    help='Prephysics diagnostic placement on existing bench; never task success')
parser.add_argument('--passive-finger-leaders', action='store_true', help='Causal diagnostic: zero finger leader motor gains/effort, preserve free joints/mimics')
parser.add_argument('--bench-clear-setup', action='store_true', help='Prephysics front-desktop placement: tool yaw90, x=.27, z=1.04; diagnostic only')
parser.add_argument('--hand-contact-stiffness', type=float, choices=[0.,500.,1000.],default=0.,help='Optional declared HAND-only implicit spring N/m; damping1 Ns/m, force spring')
parser.add_argument('--lowest-hand-contact',action='store_true',help='Plan with lowest actual left-hand convex vertex and its exact native link frame')
parser.add_argument('--hand-preshape',choices=['flat','palm_low','palm_low_near'],default='flat',help='Labelled prephysics joint setup; palm_low keeps fingers above palm contact surface')
parser.add_argument('--capture-video',action='store_true',help='Authorized native 640x480 headless Kit capture; requires HEADLESS=1 and --visualizer kit')
parser.add_argument('--hold', action='store_true', help='Negative palm-preshape hold; no IK motion or contact success')
parser.add_argument('--tool', choices=['rubber_mallet', 'combination_pliers'], default='rubber_mallet')
parser.add_argument('--candidate', action='store_true', required=True)
AppLauncher.add_app_launcher_args(parser)
args = parser.parse_args()
if args.capture_video:
    import os
    assert os.environ.get('HEADLESS')=='1' and 'kit' in (args.visualizer or [])
    args.enable_cameras = True
assert 1 <= args.steps <= 240
from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext
with SimulationAppContext(args):
    import torch
    from pxr import Usd, UsdPhysics
    from isaaclab.sim.utils import get_current_stage
    from isaaclab_arena.environments.isaaclab_arena_environment import IsaacLabArenaEnvironment
    from isaaclab_arena.environments.arena_env_builder import ArenaEnvBuilder
    from isaaclab_arena.environments.arena_env_builder_cfg import ArenaEnvBuilderCfg
    from green_arena.embodiment import GreenChallengeEmbodiment
    from scenes.green_factory import make_scene
    from green_task.observations import LiveGeometry, TOOL_PACKAGES, tensor
    from green_task.contacts import NativeContactEvidence, GeometricHandSeparation
    from green_task.guard import RolloutGuard, ForbiddenWrite
    from green_task.task import CollectionRuntime
    from green_task.scope import ClosedScopeCertificate, OwnedJointDriver, callable_id
    from green_probe.profiling import ProfiledCertificate, measured, TIMINGS, candidate_inventory, controller_entrypoints
    from green_probe.ik import SealedIKPort
    from green_probe.audit import drive_audit, _values
    from green_probe.rotor import configure_rotors, REFERENCE_SHA256
    from green_probe.collision import CookedGeometry, CombinedGeometry, support_rays, world_bounds, tool_surface_points, lowest_left_contact
    from green_probe.material import configure_hand_material, material_audit
    from green_probe.capture import configure_capture,prepare_capture,capture_sources,finish_capture,render_pose_audit
    from green_probe.limits import feasible_leader_limits, inward_command_bounds
    from green_probe.controller import make_controller, configure_drives, contact_stops

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    def clean(value):
        if isinstance(value, float) and not math.isfinite(value):
            return str(value)
        if isinstance(value, dict):
            return {k: clean(v) for k, v in value.items()}
        return [clean(v) for v in value] if isinstance(value, (list, tuple)) else value
    def save(name, value):
        (out / name).write_text(json.dumps(clean(value), indent=2, allow_nan=False))
    embodiment = GreenChallengeEmbodiment()
    parameters = configure_drives(embodiment, finger_speed=args.finger_speed, finger_damping=args.finger_damping,
        passive_finger_leaders=args.passive_finger_leaders)
    rotors = configure_rotors(embodiment.scene_config.robot.actuators, args.drive_reference,
        args.finger_armature_scale) if args.finger_armature_scale else {}
    embodiment.scene_config.robot.spawn.make_uninstanceable = True
    if args.hand_contact_stiffness:
        embodiment.scene_config.robot.spawn = configure_hand_material(embodiment.scene_config.robot.spawn,args.hand_contact_stiffness)
    # Authored before physics: neutral freebase diagnostic setup, not walking.
    embodiment.scene_config.robot.init_state.pos = (0., 0., .8508439210290347)
    embodiment.scene_config.robot.init_state.joint_pos.update({s+'_'+n+'_joint': v for s in ('left', 'right') for n,v in [('hip_pitch',-.35),('knee_pitch',.7),('ankle_pitch',-.35)]})
    scene = make_scene(args.cache)
    from isaaclab_arena.utils.pose import Pose
    # Existing real bench supports tools naturally. Robot remains unsupported/freebase.
    scene.assets['workbench'].set_initial_pose(Pose(position_xyz=(.48, 1.01, 0.), rotation_xyzw=(0., 0., 1., 0.)))
    scene.assets['rubber_mallet'].set_initial_pose(Pose(position_xyz=(.43, .30, .673305)))
    scene.assets['combination_pliers'].set_initial_pose(Pose(position_xyz=(.30, .43, .673243)))
    if args.mode == 'palm':
        embodiment.scene_config.robot.init_state.pos = (0., 0., .905)
        posture = {s+'_'+n+'_joint': v for s in ('left', 'right') for n,v in
            [('hip_pitch',0.),('knee_pitch',0.),('ankle_pitch',0.),('shoulder_yaw',-.3 if s=='left' else .3),
             ('elbow_pitch',-1.4),('elbow_yaw',-1.57 if s=='left' else 1.57)]}
        if args.bench_clear_setup:
            posture.update(right_shoulder_yaw_joint=0.,right_elbow_pitch_joint=0.,right_elbow_yaw_joint=0.)
        if args.hand_preshape in ('palm_low','palm_low_near'):
            posture.update(left_elbow_yaw_joint=-.77,left_wrist_roll_joint=.4,left_wrist_pitch_joint=-.4)
        if args.hand_preshape=='palm_low_near':
            posture.update(left_elbow_pitch_joint=-1.25)
        embodiment.scene_config.robot.init_state.joint_pos.update(posture)
        for n, drive in embodiment.scene_config.robot.actuators.items():
            if any(k in n for k in ('shoulder', 'elbow', 'wrist')) and drive.stiffness != 0:
                drive.effort_limit_sim, drive.velocity_limit_sim = (2. if 'wrist' in n else 20.), .15
                drive.stiffness, drive.damping = (20.,1.) if 'wrist' in n else (40.,3.)
                parameters[n] = [drive.effort_limit_sim, drive.velocity_limit_sim, drive.stiffness, drive.damping]
        # Diagnostic repositioning of the EXISTING fixed-base bench only; no robot fixture.
        scene.assets['workbench'].set_initial_pose(Pose(position_xyz=(.45, 0., .32), rotation_xyzw=(0.,0.,1.,0.)))
        for n in TOOL_PACKAGES:
            if n == args.tool:
                scene.assets[n].set_initial_pose(Pose(position_xyz=(.27 if args.bench_clear_setup else (.43 if n=='rubber_mallet' else .27),
                    args.tool_y, 1.04 if args.bench_clear_setup else .993313),
                    rotation_xyzw=(0.,0.,2**-.5,2**-.5) if args.bench_clear_setup else (0.,0.,0.,1.)))
            else:
                scene.assets[n].set_initial_pose(Pose(position_xyz=(2.+list(TOOL_PACKAGES).index(n), -1., .04)))
    def configure(cfg):
        cfg.sim.dt, cfg.decimation = .001, 33
        cfg.sim.enable_scene_query_support = True
        cfg.sim.render_interval = 33
        cfg.episode_length_s = 120.
        if args.capture_video:
            configure_capture(cfg,out,args.steps)
        return cfg
    arena = IsaacLabArenaEnvironment('green_contact_candidate', scene,
        embodiment=embodiment, env_cfg_callback=configure)
    builder = ArenaEnvBuilder(arena, ArenaEnvBuilderCfg(num_envs=2, env_spacing=20.,
        seed=19, solve_relations=False, device=args.device))
    env = measured('build', builder.make_registered).unwrapped
    import carb.settings
    settings = carb.settings.get_settings()
    settings.set('/physics/disableContactProcessing', False)
    measured('reset', env.reset)
    robot, stage = env.scene['robot'], get_current_stage()
    assert len(env.scene['combination_pliers'].body_names) > 1
    assert not robot.is_fixed_base and robot.num_bodies == 106 and robot.num_joints == 53
    if args.hand_contact_stiffness:
        hand_material = material_audit(robot,stage)
        save('hand-contact-material.json',hand_material)
        for row in hand_material['native_compliance'][0]:
            assert sum(v[0]>0. for v in row)==26
            assert all(v[0] in (0.,args.hand_contact_stiffness) and (v[0]==0. or v[1]==1.) for v in row)
    descendants = {'left_hand_base_link', 'right_hand_base_link'}
    while True:
        expanded = descendants | {j.find('child').get('link') for j in embodiment.source.findall('joint') if j.find('parent').get('link') in descendants}
        if expanded == descendants:
            break
        descendants = expanded
    def actors(root, asset):
        mapping = {p.GetName(): str(p.GetPath()) for p in Usd.PrimRange(stage.GetPrimAtPath(root)) if p.HasAPI(UsdPhysics.RigidBodyAPI)}
        assert set(mapping) == set(asset.body_names)
        return mapping
    hands, tools = {}, {}
    for i in range(2):
        prefix = f'/World/envs/env_{i}/'
        mapping = actors(prefix + 'Robot', robot)
        assert descendants <= set(mapping)
        hands[i] = {mapping[n] for n in descendants}
        tools[i] = {p: set(actors(prefix + n, env.scene[n]).values()) for n, p in TOOL_PACKAGES.items()}
    roots = {'robot': '/World/envs/env_0/Robot', **{n: '/World/envs/env_0/' + n for n in TOOL_PACKAGES}}
    tool_geometry = LiveGeometry(env, stage, {n: roots[n] for n in TOOL_PACKAGES})
    geometry = LiveGeometry(env, stage, roots, packages={'robot': 'hands', **TOOL_PACKAGES}, selected_bodies={'robot': descendants})
    save('collision-authored.json', {str(p.GetPath()):dict(schemas=p.GetAppliedSchemas(),attributes={a.GetName():repr(a.Get())
        for a in p.GetAttributes() if a.GetName().startswith(('physics:','physxCollision:','physxConvex'))})
        for p in stage.Traverse() if p.HasAPI(UsdPhysics.CollisionAPI)})
    shape_offsets = {name:{method: _values(getattr(env.scene[name].root_view,method)())
        for method in ('get_contact_offsets','get_rest_offsets')} for name in ('robot',*TOOL_PACKAGES,'workbench')}
    save('native-shape-offsets.json', shape_offsets)
    cooked = measured('cooked_geometry', CookedGeometry, env, stage,
        {**roots,'workbench':'/World/envs/env_0/workbench'},
        {'robot':'hands',**TOOL_PACKAGES,'workbench':'bench'}, descendants)
    save('cooked-colliders.json', cooked.audit)
    save('cooked-initial-geometry.json', cooked.sample())
    save('support-rays.json', support_rays(env,args.tool))
    geometry = CombinedGeometry(geometry, cooked)
    if args.capture_video:
        save('capture-inventory.json',prepare_capture(env,stage,out))
    ledger = (out / 'substeps.jsonl').open('w')
    class LoggedContacts(NativeContactEvidence):
        def _contacts(self, headers, data, anchors):
            super()._contacts(headers, data, anchors)
            for h in headers:
                paths = [str(self.decode(h.actor0)), str(self.decode(h.actor1))]
                pair = set(paths)
                peak = max((math.sqrt(sum(float(v)**2 for v in p.impulse))
                    for p in data[h.contact_data_offset:h.contact_data_offset+h.num_contact_data]), default=0.)
                for i in range(2):
                    for package, actors in self.tools[i].items():
                        if pair & self.hands[i] and pair & actors:
                            self.impulses[i][package] = max(self.impulses[i][package], peak)
                            if any(p.endswith('/left_hand_base_link') for p in paths):
                                self.palm_impulses[i] = max(self.palm_impulses[i], peak)
                if any('/Robot/' in p for p in paths) and any('/workbench/' in p for p in paths):
                    for i in range(2):
                        if any(f'/env_{i}/' in p for p in paths):
                            self.bench_loads[i].append(dict(actors=paths,peak_raw_impulse=peak))
                            self.brace_violations[i] |= peak > 1e-8
            ledger.write(json.dumps(dict(kind='events', step=env.common_step_counter,
                events=[dict(actor0=str(self.decode(h.actor0)), actor1=str(self.decode(h.actor1)), type=int(h.type), count=h.num_contact_data, offset=h.contact_data_offset) for h in headers],
                points=clean([dict(position=list(p.position), normal=list(p.normal), impulse=list(p.impulse), separation=p.separation) for p in data]))) + '\n')
        def _substep(self, dt):
            if settings.get('/physics/disableContactProcessing'):
                self.errors.append('contact_processing_disabled')
            super()._substep(dt)
            ledger.write(json.dumps(dict(kind='substep', step=env.common_step_counter,
                substep=self.window.substeps, joint_velocity=clean(wp.to_torch(robot.root_view.get_dof_velocities()).cpu().tolist()), active=[sorted(p) for p in self.window.active])) + '\n')
    probe = LoggedContacts(env, stage, hands, tools)
    probe.brace_violations = [False,False]
    guard = RolloutGuard(env, native_probe=probe)
    probe.separator = GeometricHandSeparation(geometry)
    term = env.action_manager.get_term('joints')
    bounds = tensor(robot.data.joint_pos_limits)[0, term._joint_ids].clone()
    initial = tensor(robot.data.joint_pos)[0, term._joint_ids].clone()
    names = [robot.joint_names[i] for i in term._joint_ids]
    feasible = feasible_leader_limits(embodiment.source)
    bounds = inward_command_bounds(bounds, names, feasible)
    save('command-limits.json', feasible)
    port = make_controller(names, bounds[:, 0], bounds[:, 1], initial, mode=args.mode)
    palm_seen = torch.zeros(2, dtype=torch.bool, device=env.device)
    previous_targets = initial.repeat(2,1)
    if args.mode == 'palm':
        arm_names = ['left_'+n+'_joint' for n in ('shoulder_pitch','shoulder_roll','shoulder_yaw','elbow_pitch','elbow_yaw','wrist_pitch','wrist_roll')]
        arm_ids = [names.index(n) for n in arm_names]
        port = SealedIKPort(bounds[:,0], bounds[:,1], initial, arm_ids,
            [names.index(s+'_ankle_pitch_joint') for s in ('left','right')])
        palm_id = robot.body_names.index('left_hand_base_link')
        contact_point_B = None
        if args.lowest_hand_contact:
            palm_id,contact_point_B = lowest_left_contact(cooked)
            save('contact-planning.json',cooked.planning_report)
        assert robot.num_base_dofs == 6
        jacobian_columns = torch.tensor([int(term._joint_ids[i])+robot.num_base_dofs for i in arm_ids], device=env.device)
        palm_geometry = LiveGeometry(env, stage, {'robot': roots['robot']}, packages={'robot':'palm'}, selected_bodies={'robot':{'left_hand_base_link'}})
        palm_boxes, tool_boxes = palm_geometry.sample()['palm'], tool_geometry.sample()[TOOL_PACKAGES[args.tool]]
        start_pose = tensor(robot.data.body_link_pose_w)[:, palm_id].clone()
        touch_pose = start_pose.clone()
        from isaaclab.utils.math import quat_apply
        delta = torch.tensor([[(t['min_C'][0]+t['max_C'][0]-p['min_C'][0]-p['max_C'][0])/2 if args.bench_clear_setup else 0., (t['min_C'][1]+t['max_C'][1]-p['min_C'][1]-p['max_C'][1])/2,
            t['max_C'][2]-.002-p['min_C'][2]] for p,t in zip(palm_boxes,tool_boxes)], device=env.device)
        touch_pose[:,:3] += quat_apply(tensor(env.scene['crate'].data.root_link_pose_w)[:,3:], delta)
        if args.bench_clear_setup:
            hand_W, tool_W = world_bounds(palm_geometry,'robot'),world_bounds(cooked,args.tool)
            anchor = tool_surface_points(env,args.tool,cooked)
            palm_anchor = torch.cat((hand_W.mean(1)[:,:2],hand_W[:,0,2:3]),dim=1)
            touch_pose[:,:3] = start_pose[:,:3]+anchor-palm_anchor
            touch_pose[:,2] -= .002
            tracking_offset = touch_pose[:,:3]-anchor
            if contact_point_B is not None:
                tracking_offset = -quat_apply(start_pose[:,3:],contact_point_B.repeat(2,1))
                tracking_offset[:,2] -= .002
                touch_pose[:,:3] = anchor+tracking_offset
        ik_retreat = torch.zeros(2, dtype=torch.bool, device=env.device)
        retreat_pose = start_pose.clone()
        if args.hold:
            port = make_controller(names, bounds[:,0], bounds[:,1], initial, mode='standing')
        save('ik-setup.json', dict(body=robot.body_names[palm_id], contact_point_B=contact_point_B.tolist() if contact_point_B is not None else None, frame='WORLD link-origin', base_dofs=6,
            jacobian_columns=jacobian_columns.tolist(), start=start_pose.tolist(), touch=touch_pose.tolist(),
            bench_translation=[.45,0.,.32], fixture='original ready bench fixed-base only; robot unsupported'))
    sources = {}
    import green_probe.audit, green_probe.rotor, green_probe.collision, green_probe.material, green_probe.capture
    import green_probe.ik, green_probe.limits
    import green_probe.assess, green_probe.profiling
    import green_task.task
    import green_task.scope, green_task.contacts, green_task.guard, green_task.observations
    import green_arena.embodiment, green_arena.inputs, scenes.green_factory, green_probe.controller
    for module in (green_probe.capture, green_probe.material, green_probe.collision, green_probe.rotor, green_probe.audit, green_probe.limits, green_probe.ik, green_probe.profiling, green_probe.assess, green_task.task, green_task.scope, green_task.contacts, green_task.guard, green_task.observations,
                   green_arena.embodiment, green_arena.inputs, scenes.green_factory, green_probe.controller):
        path = Path(module.__file__).resolve()
        sources[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    for path in (Path(scenes.green_factory.__file__).resolve().parents[1] / 'configs/factory_asset_sources.generated.json',
                 *[Path(args.cache) / 'arena' / (n + '.usda') for n in (*TOOL_PACKAGES, 'crate', 'workbench')]):
        sources[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    sources[str(Path(__file__).resolve())] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    sources.update(green_arena.inputs.PINS)
    if args.capture_video:
        sources.update(capture_sources(env))
    if rotors:
        sources[str(Path(args.drive_reference).resolve())] = REFERENCE_SHA256
    inventory = candidate_inventory(SimpleNamespace(env=env, stage=stage, guard=guard, port=port, probe=probe))
    manifest = dict(schema=1, trust='pinned_vendor_solver_and_immutable_files',
        contact_reporting_reviewed=True, contact_processing_disabled=False, independent_review=False, status='EXPLICIT_CANDIDATE_SELF_AUDIT_ONLY', controller_kind=type(port).__name__,
        source_sha256=sources, inventory=inventory,
        simulation_parameters=dict(mode=args.mode,tool=args.tool,hold=args.hold,tool_y=args.tool_y,bench_clear_setup=args.bench_clear_setup,
            drives=parameters,armatures=rotors,passive_finger_leaders=args.passive_finger_leaders,
            native_shape_offsets=shape_offsets,physical_impulse_threshold=1e-8,hand_contact_stiffness=args.hand_contact_stiffness,lowest_hand_contact=args.lowest_hand_contact,hand_preshape=args.hand_preshape),
        owned_callbacks=[callable_id(LoggedContacts._contacts), callable_id(LoggedContacts._substep)],
        unsupported=['arbitrary Python/C++ plugins', 'new native handles outside owned guard'],
        contact_review_note='Legacy schema marker records builder self-audit only; independent QA outstanding')
    save('candidate.json', manifest)
    certificate = ProfiledCertificate(manifest, env, stage, guard, port, probe)
    probe.certificate = certificate
    driver = OwnedJointDriver(env, port, certificate)
    import warp as wp
    audit = drive_audit(robot, stage)
    save('drive-audit.json', audit)
    save('rotor-assumption.json', dict(scale=args.finger_armature_scale, reference_sha256=REFERENCE_SHA256,
        joint_armature_kg_m2=rotors, hardware_identified=False, body_inertias_changed=False))
    for name, value in rotors.items():
        index = robot.joint_names.index(name)
        assert all(math.isclose(row[index], value, rel_tol=1e-6) for row in
            audit['native_in_public_order']['get_dof_armatures']), name
    if args.passive_finger_leaders:
        for name in names:
            if any(f in name for f in ('thumb','index','middle','ring','pinky')):
                index = robot.joint_names.index(name)
                for key in ('get_dof_stiffnesses','get_dof_dampings','get_dof_max_forces'):
                    assert all(row[index] == 0. for row in audit['native_in_public_order'][key]), (name,key)
    save('native-masses.json', {n: wp.to_torch(env.scene[n].root_view.get_masses()).cpu().tolist() for n in ('robot', *TOOL_PACKAGES)})
    save('native-caps.json', {n: wp.to_torch(getattr(robot.root_view, n)()).cpu().tolist() for n in ('get_dof_max_velocities', 'get_dof_max_forces')})
    collision_map = {}
    for actor in sorted(set.union(*hands.values())):
        collision_map[actor] = dict(schemas=stage.GetPrimAtPath(actor).GetAppliedSchemas(), colliders=[])
        for prim in Usd.PrimRange(stage.GetPrimAtPath(actor)):
            if prim.HasAPI(UsdPhysics.CollisionAPI):
                owner = prim
                while not owner.HasAPI(UsdPhysics.RigidBodyAPI):
                    owner = owner.GetParent()
                if str(owner.GetPath()) == actor:
                    collision_map[actor]['colliders'].append(str(prim.GetPath()))
    save('collision-map.json', collision_map)
    save('parameters.json', dict(seed=19, dt=.001, decimation=33, solver=[32, 4],
        drives_effort_speed_kp_kd=parameters, setup=('prephysics neutral legs/bent arms' if args.mode=='palm' else 'prephysics crouched pose')+'; freebase Green, existing bench/tool placement; no task success',
        initial_root=tensor(robot.data.root_link_pose_w).tolist(), joint_names=names,
        initial_joints=initial.tolist(), backend_joint_names=list(robot.backend_joint_names), command_bounds=bounds.tolist(), native_maps=inventory['native_maps']))
    def geometry_gaps(sample):
        return [{p: min((max(max(a-d, c-b) for a,b,c,d in zip(sample[p][i]['min_C'], sample[p][i]['max_C'], lo, hi))
            for lo, hi in sample['hands'][i]['link_bounds_C']), default=float('nan')) for p in TOOL_PACKAGES.values()} for i in range(2)]
    initial_geometry = geometry.sample()
    save('initial-geometry.json', initial_geometry)
    a, b = [initial_geometry[p] for p in list(TOOL_PACKAGES.values())[:2]]
    assert all(max(max(c-e,d-f) for c,d,e,f in zip(a[i]['min_C'], b[i]['min_C'], b[i]['max_C'], a[i]['max_C'])) > .01 for i in range(2)), 'Initial tool/tool AABB overlap'
    initial_gaps = geometry_gaps(initial_geometry)
    save('initial-gaps.json', initial_gaps)
    robot_offset = max(v for row in shape_offsets['robot']['get_contact_offsets'] for v in row)
    clearance = {p: max(.01, .005+robot_offset+max(v for row in shape_offsets[n]['get_contact_offsets'] for v in row)) for n,p in TOOL_PACKAGES.items()}
    save('initial-clearance-margin.json', clearance)
    assert all(r[p] > clearance[p] for r in initial_gaps for p in TOOL_PACKAGES.values()), 'Initial native/visual hand-tool envelope gap must exceed offsets plus margin'
    evidence = []
    runtime = CollectionRuntime(env, tool_geometry, evidence=lambda _: evidence)
    rows = []
    step_ledger = (out/'steps.jsonl').open('w')
    def record_step(row):
        step_ledger.write(json.dumps(row,allow_nan=False)+'\n')
        step_ledger.flush()
        if row['step'] % 20 == 0:
            save('steps.json',rows)
    completed = False
    fractions = torch.zeros((2, 2), device=env.device)
    touched = torch.zeros((2, 2), device=env.device, dtype=torch.bool)
    from green_probe.assess import transitions
    selected = [TOOL_PACKAGES[args.tool]] if args.mode == 'palm' else list(TOOL_PACKAGES.values())[:2]
    try:
        for step in range(args.steps):
            # Linear interpolation between bounded frozen targets, exclusively joint actuation.
            close_steps, open_at = 20, 30
            phase = min(step / close_steps, 1.) if step < open_at else min((step - open_at) / 12., 1.)
            observation = [1-phase, phase, 0.] if step < open_at else [0., 1-phase, phase]
            phases = torch.tensor([observation] * 2, device=env.device)
            if args.mode == 'full':
                active = min(step // 40, 1)
                for i in range(2):
                    for k in range(2):
                        closing = k == active and not touched[i, k] and step % 40 < 25
                        fractions[i, k] = torch.clamp(fractions[i, k] + (.05 if closing else -.1), 0., 1.)
                assert (fractions.sum(1) <= 1.).all()
                phases = torch.cat((1.-fractions.sum(1, keepdim=True), fractions), dim=1)
            observation = torch.cat((phases, tensor(robot.data.projected_gravity_b)[:, :1], tensor(robot.data.root_ang_vel_b)[:, 1:2]), dim=1)
            if args.mode == 'palm' and not args.hold:
                goals = touch_pose.clone() if step >= 8 else start_pose.clone()
                if args.bench_clear_setup and step >= 8:
                    tool_W = world_bounds(cooked,args.tool)
                    anchor = tool_surface_points(env,args.tool,cooked)
                    goals[:,:3] = anchor+tracking_offset
                goals[ik_retreat] = retreat_pose[ik_retreat]
                J = tensor(robot.data.body_link_jacobian_w)[:, palm_id].index_select(-1, jacobian_columns)
                assert J.shape == (2,6,7)
                observation = torch.cat((tensor(robot.data.joint_pos)[:, term._joint_ids],
                    previous_targets,
                    tensor(robot.data.body_link_pose_w)[:,palm_id], goals, J.reshape(2,-1),
                    tensor(robot.data.projected_gravity_b)[:,:1], tensor(robot.data.root_ang_vel_b)[:,1:2]), dim=1)
            probe.impulses = [{p:0. for p in TOOL_PACKAGES.values()} for _ in range(2)]
            probe.palm_impulses = [0.,0.]
            probe.bench_loads = [[],[]]
            approach_started = not args.hold and args.mode in ('palm','full') and step >= (8 if args.mode=='palm' else 1)
            if args.mode == 'palm' and not args.hold:
                previous_targets = port.targets(observation).detach().clone()
            try:
                measured('driver.step', driver.step, observation)
            except Exception as error:
                try:
                    assert controller_entrypoints(port)==manifest['inventory']['controller_entrypoints']
                    actual_inventory = certificate.inventory()
                except Exception as inventory_error:
                    actual_inventory = dict(unavailable=repr(inventory_error))
                save('scope-failure.json',dict(error=repr(error),actual=actual_inventory,
                    expected=manifest['inventory'],guard_violations=guard.violations,
                    contact_errors=probe.errors,contact_substeps=probe.window.substeps))
                raise
            if args.mode == 'palm':
                palm_contacts = [any(any(a.endswith('/left_hand_base_link') for a in pair) and pair & probe.tools[i][TOOL_PACKAGES[args.tool]]
                    for pair in probe.window.touched) for i in range(2)]
            evidence = measured('guard', guard, env)
            if args.mode == 'full':
                for i, stop in enumerate(contact_stops(probe.last_diagnostics)):
                    touched[i, active] |= stop
            if args.mode == 'palm':
                for i, stop in enumerate(contact_stops(probe.last_diagnostics)):
                    loaded = stop and max(probe.impulses[i].values()) > 1e-8
                    if loaded and not ik_retreat[i] and args.lowest_hand_contact:
                        retreat_pose[i] = tensor(robot.data.body_link_pose_w)[i,palm_id].clone()
                        retreat_pose[i,2] += .04
                        retreat_pose[i,3:] = start_pose[i,3:]
                    ik_retreat[i] |= loaded
                    palm_seen[i] |= approach_started and palm_contacts[i] and probe.palm_impulses[i] > 1e-8 and evidence[i]['released'][TOOL_PACKAGES[args.tool]] is False
            task_report = measured('runtime.step', runtime.step)
            assert runtime.report() == runtime.report() == task_report, 'Repeated read changed task dwell'
            pose, velocity = tensor(robot.data.body_link_pose_w), tensor(robot.data.body_lin_vel_w)
            finite = all(bool(torch.isfinite(tensor(env.scene[n].data.body_link_pose_w)).all()
                and torch.isfinite(tensor(env.scene[n].data.body_lin_vel_w)).all()
                and torch.isfinite(tensor(env.scene[n].data.body_ang_vel_w)).all()) for n in ('robot', *TOOL_PACKAGES, 'crate', 'workbench'))
            finite &= bool(torch.isfinite(tensor(robot.data.joint_pos)).all() and torch.isfinite(tensor(robot.data.joint_vel)).all())
            upright = (tensor(robot.data.root_pos_w)[:, 2] > .55) & (tensor(robot.data.projected_gravity_b)[:, 2] < -.6)
            sample = measured('geometry.sample', geometry.sample)
            gaps = geometry_gaps(sample)
            q = tensor(robot.data.joint_pos)
            residuals = {j.get('name'): (q[:, robot.joint_names.index(j.get('name'))] - float(j.find('mimic').get('multiplier', 1)) * q[:, robot.joint_names.index(j.find('mimic').get('joint'))] - float(j.find('mimic').get('offset', 0))).tolist()
                for j in embodiment.source.findall('joint') if j.find('mimic') is not None}
            row = dict(step=step, time=(step+1)*env.step_dt, root=tensor(robot.data.root_link_pose_w).tolist(),
                upright=upright.tolist(), finite=finite, evidence=evidence,
                contacts=probe.last_diagnostics, geometry=sample, violations=guard.violations, task_report=task_report,
                joints=tensor(robot.data.joint_pos).tolist(), joint_velocity=tensor(robot.data.joint_vel).tolist(),
                body_velocity=velocity.tolist(), geometry_gap_m=gaps, cooked_geometry=cooked.sample(),
                raw_peak_contact_impulses=probe.impulses, approach_started=approach_started,
                no_robot_support=[not flag for flag in probe.brace_violations],bench_contact_telemetry=probe.bench_loads,
                transmitted_contact=[{p:approach_started and probe.impulses[i][p]>1e-8 and probe.last_diagnostics[i]['hand_tool_contact'][p] for p in TOOL_PACKAGES.values()} for i in range(2)],
                mimic_residual_rad=residuals, commanded_observation=observation.tolist())
            if args.capture_video and step >= 40:
                row['render_pose_audit'] = render_pose_audit(env,stage)
            rows.append(clean(row))
            measured('serialize', record_step, row)
            save('timings.json', TIMINGS)
            print('PROBE_STEP', step, finite, upright.tolist(), [d['hand_tool_contact'] for d in probe.last_diagnostics], flush=True)
            if not finite or not upright.all():
                raise AssertionError('Nonfinite/fallen body; preserve failed physical run')
            assert not probe.errors, 'Native evidence invalid: '+repr(probe.errors)
            assert all(row['no_robot_support']), 'Physical no-brace gate failed: transmitted Robot/bench impulse'
            if args.mode in ('full','palm') and all(all(r.values()) for r in transitions(rows,selected)):
                break  # All actual physical dwell gates passed; no wall-time inference.
        # Same-tick reads cannot earn dwell: this probe has no task-success counter.
        before = tensor(robot.data.root_link_pose_w)[1].clone()
        before_report = runtime.report()[1]
        before_last = runtime.last[1].clone()
        env._reset_idx(torch.tensor([0], device=env.device))
        guard.reset([0])
        runtime.reset([0])
        assert runtime.report()[1] == before_report and torch.equal(runtime.last[1], before_last)
        assert torch.equal(tensor(robot.data.root_link_pose_w)[1], before)
        injected = []
        assert certificate.valid(env), 'Injection baseline is already invalid'
        controller_class, original_target = type(port),type(port).targets
        controller_class.targets = lambda *_: (_ for _ in ()).throw(AssertionError('Unreviewed controller must never run'))
        assert not certificate.valid(env), 'Unknown controller entrypoint escaped inventory'
        controller_class.targets = original_target
        assert certificate.valid(env), 'Restored controller did not restore inventory'
        for asset in (robot, env.scene['rubber_mallet']):
            try:
                view = asset.root_view
                setter, getter = ('set_root_transforms', 'get_root_transforms') if hasattr(view, 'set_root_transforms') else ('set_transforms', 'get_transforms')
                getattr(view, setter)(getattr(view, getter)(), indices=torch.tensor([0], device=env.device))
            except ForbiddenWrite:
                injected.append('native_write_denied')
            else:
                raise AssertionError('Native write escaped')
        guard.reset([0])
        from pxr import UsdGeom
        prim = stage.GetPrimAtPath('/World/envs/env_0/rubber_mallet')
        xform = UsdGeom.Xformable(prim)
        old_order = xform.GetXformOpOrderAttr().Get()
        op = xform.AddTranslateOp(opSuffix='forbidden_probe')
        op.Set((.001,0.,0.))  # Deliberate post-rollout negative injection, never controller actuation.
        assert guard(env)[0]['forbidden_motion'] is True, 'USD pose edit escaped motion guard'
        xform.GetXformOpOrderAttr().Set(old_order)
        prim.RemoveProperty(op.GetOpName())
        guard.reset([0])
        assert certificate.valid(env), 'Attachment injection baseline is invalid'
        UsdPhysics.FixedJoint.Define(stage, '/World/envs/env_0/injected_attachment')
        assert guard.violations[0]
        assert not certificate.valid(env)
        stage.RemovePrim('/World/envs/env_0/injected_attachment')
        guard.reset([0])
        assert certificate.valid(env), 'Callback injection baseline is invalid'
        old = env.cfg.events.reset.func
        env.cfg.events.reset.func = lambda: None
        assert not certificate.valid(env), 'Unknown configured callback escaped inventory'
        env.cfg.events.reset.func = old
        assert certificate.valid(env), 'Restored callback did not restore the declared inventory'
        save('injections.json', dict(denied=injected, attachment_invalidated=True,
            stage_pose_motion_invalidated=True,unknown_callback_invalidated=True,clean_baselines=True,
            controller_entrypoint_replacement_invalidated=True,
            previous_reset=str(old), reset_isolation=True, repeated_reports=True))
        selected = [TOOL_PACKAGES[args.tool]] if args.mode == 'palm' else list(TOOL_PACKAGES.values())[:2]
        assert args.mode not in ('full','palm') or all(all(r.values()) for r in transitions(rows, selected)), 'Missing native contact/release transition'
        if args.capture_video:
            save('capture-result.json',finish_capture(env,out,rows,TOOL_PACKAGES[args.tool]))
        completed = True
    finally:
        save('steps.json',rows)
        step_ledger.close()
        save('result.json', dict(kind='candidate_diagnostic_only', steps=len(rows), mode=args.mode, hold=args.hold, tool=args.tool, palm_seen=palm_seen.tolist(), passed=completed,
            independent_review=False, full_task_success=False, transitions=transitions(rows, selected),
            no_robot_support=[not flag for flag in probe.brace_violations], errors=certificate.errors))
        ledger.close()
        probe.close()
        guard.close()
        env.close()
