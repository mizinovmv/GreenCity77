"""Arena build/reset and passive native physics diagnostics; never a walking policy."""
import argparse
import faulthandler
import json

faulthandler.enable()
faulthandler.dump_traceback_later(60, repeat=True)
from isaaclab.app import AppLauncher
parser = argparse.ArgumentParser()
AppLauncher.add_app_launcher_args(parser)
parser.add_argument('--physics_dt', type=float, default=1./1000.)
args = parser.parse_args()
from isaaclab_arena.utils.isaaclab_utils.simulation_app import SimulationAppContext

with SimulationAppContext(args):
    import torch
    import isaaclab.sim as sim
    from isaaclab.sensors import ContactSensorCfg
    from isaaclab.assets import AssetBaseCfg
    from isaaclab.utils import configclass
    from isaaclab.utils.math import matrix_from_quat, quat_from_euler_xyz
    from isaaclab_arena.assets.registries import AssetRegistry
    from isaaclab_arena.environments.isaaclab_arena_environment import IsaacLabArenaEnvironment
    from isaaclab_arena.environments.arena_env_builder import ArenaEnvBuilder
    from isaaclab_arena.environments.arena_env_builder_cfg import ArenaEnvBuilderCfg
    from isaaclab_arena.scene.scene import Scene
    from green_arena.embodiment import GreenChallengeEmbodiment

    @configclass
    class SmokeSceneCfg:
        ground = AssetBaseCfg(prim_path='/World/Ground',
            spawn=sim.CuboidCfg(size=(200., 200., .1), collision_props=sim.CollisionPropertiesCfg()),
            init_state=AssetBaseCfg.InitialStateCfg(pos=(0., 0., -.05)))
        contacts = ContactSensorCfg(prim_path='{ENV_REGEX_NS}/Robot/.*', update_period=0.)
        light = AssetBaseCfg(prim_path='/World/Light', spawn=sim.DomeLightCfg(intensity=1000.))
    class SmokeScene(Scene):
        def get_scene_cfg(self):
            return SmokeSceneCfg()
    embodiment = AssetRegistry().get_asset_by_name('green_challenge_joint')()
    assert isinstance(embodiment, GreenChallengeEmbodiment)
    def configure(cfg):
        cfg.sim.dt = args.physics_dt
        cfg.decimation = round((1./30.) / args.physics_dt)
        cfg.sim.render_interval = cfg.decimation
        return cfg
    arena = IsaacLabArenaEnvironment('green_robot_physics', SmokeScene(), embodiment=embodiment,
                                    env_cfg_callback=configure)
    env = ArenaEnvBuilder(arena, ArenaEnvBuilderCfg(num_envs=2, env_spacing=10.,
                          solve_relations=False, device=args.device)).make_registered().unwrapped
    env.reset()
    robot = env.scene['robot']
    def tensor(value):
        return value.torch if hasattr(value, 'torch') else value
    joints = {j.attrib['name']: j for j in embodiment.source.findall('joint') if j.attrib['type'] != 'fixed'}
    print('NATIVE_MAPPING', json.dumps(robot.joint_names), 'BODIES', robot.num_bodies, flush=True)
    assert set(robot.joint_names) == set(joints), 'Native DOFs dropped or added'
    assert robot.num_bodies == 106
    assert not robot.is_fixed_base
    for link in embodiment.source.findall('link'):
        inertial = link.find('inertial')
        if inertial is None:
            continue
        index = robot.body_names.index(link.get('name'))
        mass = float(inertial.find('mass').get('value'))
        assert torch.allclose(tensor(robot.data.body_mass)[:, index],
                              torch.full((2,), mass, device=env.device), rtol=1e-4, atol=1e-8)
        values = inertial.find('inertia').attrib
        source_tensor = torch.tensor([[float(values['i' + min(a,b) + max(a,b)]) for b in 'xyz'] for a in 'xyz'],
                                     device=env.device)
        native = tensor(robot.data.body_inertia)[:, index].reshape(2, 3, 3)
        assert torch.allclose(torch.linalg.eigvalsh(native), torch.linalg.eigvalsh(source_tensor).expand(2, 3),
                              rtol=1e-3, atol=1e-8), f'Native inertia changed: {link.get("name")}'
        origin = inertial.find('origin')
        xyz = torch.tensor([float(v) for v in origin.get('xyz', '0 0 0').split()], device=env.device)
        com = tensor(robot.data.body_com_pose_b)[:, index]
        assert torch.allclose(com[:, :3], xyz.expand(2, 3), atol=1e-6)
        rpy = torch.tensor([float(v) for v in origin.get('rpy', '0 0 0').split()], device=env.device)
        rotation = matrix_from_quat(quat_from_euler_xyz(*rpy.unbind()))
        # Tensor API returns COM inertia expressed in the rigid body prim frame.
        assert torch.allclose(native,
                              (rotation @ source_tensor @ rotation.T).expand(2, 3, 3), rtol=1e-3, atol=1e-7), (link.get('name'), native.tolist(), source_tensor.tolist(), com.tolist())
    print('NATIVE_MASS_INERTIA_COM_PASS', flush=True)
    for i, name in enumerate(robot.joint_names):
        limit = joints[name].find('limit')
        expected = torch.tensor([float(limit.get('lower')), float(limit.get('upper'))], device=env.device)
        assert torch.allclose(tensor(robot.data.joint_pos_limits)[:, i], expected.expand(2, 2), atol=1e-5)
        assert torch.allclose(tensor(robot.data.joint_effort_limits)[:, i],
                              torch.tensor(float(limit.get('effort')), device=env.device))
    action = torch.zeros((2, env.action_manager.total_action_dim), device=env.device)
    start = tensor(robot.data.root_pos_w).clone()
    for drop_step in range(15):
        env.step(action)
        q = tensor(robot.data.joint_pos)
        errors = {name: (q[:, robot.joint_names.index(name)] - float(j.find('mimic').get('multiplier', 1)) *
                  q[:, robot.joint_names.index(j.find('mimic').get('joint'))] -
                  float(j.find('mimic').get('offset', 0))).abs().max().item()
                  for name, j in joints.items() if j.find('mimic') is not None}
        assert max(errors.values()) < .05, 'Mimic error during initial drop'
        print('DROP_STEP', drop_step, errors, 'contact',
              tensor(env.scene['contacts'].data.net_forces_w).norm(dim=-1).sum(-1).tolist(), flush=True)
    fall = start[:, 2] - tensor(robot.data.root_pos_w)[:, 2]
    print('FREE_BASE_DROP', fall.tolist(), flush=True)
    assert (fall > .01).all(), 'Root failed gravity test'
    before = tensor(robot.data.root_state_w)[1].clone()
    before_q = tensor(robot.data.joint_pos)[1].clone()
    env._reset_idx(torch.tensor([0], device=env.device))
    env.scene.write_data_to_sim()
    env.scene.update(0.)
    assert torch.allclose(tensor(robot.data.root_state_w)[1], before), 'Reset changed other root'
    assert torch.allclose(tensor(robot.data.joint_pos)[1], before_q), 'Reset changed other joints'
    assert torch.allclose(tensor(robot.data.root_pos_w)[0] - env.scene.env_origins[0],
                          torch.tensor([0., 0., 2.], device=env.device), atol=1e-5)
    print('RESET_ISOLATION_PASS', flush=True)
    leader = 'left_index_proximal_joint'
    initial_leader = tensor(robot.data.joint_pos)[:, robot.joint_names.index(leader)].clone()
    action[:, embodiment.action_config.joints.joint_names.index(leader)] = 1.
    residual_max = 0.
    residuals = {}
    peaks = {}
    for step in range(180):
        env.step(action)
        q = tensor(robot.data.joint_pos)
        assert torch.isfinite(q).all() and torch.isfinite(tensor(robot.data.root_state_w)).all()
        for name, joint in joints.items():
            mimic = joint.find('mimic')
            if mimic is not None:
                error = q[:, robot.joint_names.index(name)] - (
                    float(mimic.get('multiplier', 1)) * q[:, robot.joint_names.index(mimic.get('joint'))]
                    + float(mimic.get('offset', 0)))
                residual_max = max(residual_max, error.abs().max().item())
                residuals[name] = error.abs().max().item()
                if residuals[name] > peaks.get(name, {}).get('error', -1):
                    peaks[name] = dict(error=residuals[name], step=step, time=step*env.step_dt,
                        q=q[:, robot.joint_names.index(name)].tolist(),
                        leader=q[:, robot.joint_names.index(mimic.get('joint'))].tolist(),
                        limits=dict(joint.find('limit').attrib),
                        contact=tensor(env.scene['contacts'].data.net_forces_w).norm(dim=-1).sum(-1).tolist())
        if step % 30 == 0:
            print('PHYSICS_STEP', step, 'MIMIC_RESIDUALS', residuals, 'CONTACT',
                  tensor(env.scene['contacts'].data.net_forces_w).norm(dim=-1).sum(-1).tolist(), flush=True)
    print('MIMIC_PEAKS', json.dumps(peaks), flush=True)
    moved = (tensor(robot.data.joint_pos)[:, robot.joint_names.index(leader)] - initial_leader).abs()
    print('MIMIC_LEADER_MOVED_RAD', moved.tolist(), flush=True)
    assert (moved > .005).all(), 'Mimic leader did not move under PD'
    print('MIMIC_MAX_RESIDUAL_RAD', residual_max, flush=True)
    print('FINAL_ROOT', tensor(robot.data.root_pos_w).tolist(), flush=True)
    assert residual_max < .05, 'Native mimic constraint violation'
    assert (tensor(robot.data.root_pos_w)[:, 2] > -.1).all(), 'Robot penetrated ground'
    print('GREEN_ARENA_PHYSICS_PASS', flush=True)
    # Independent QA: all native mimics under PD, then body-frame FK against URDF.
    env.reset()
    action.zero_()
    leaders = sorted({j.find('mimic').get('joint') for j in joints.values() if j.find('mimic') is not None})
    q_before = tensor(robot.data.joint_pos).clone()
    for name in leaders:
        action[:, embodiment.action_config.joints.joint_names.index(name)] = 1.
    for _ in range(8):
        env.step(action)
    q = tensor(robot.data.joint_pos)
    assert torch.isfinite(tensor(robot.data.joint_vel)).all()
    assert torch.isfinite(tensor(robot.data.body_state_w)).all()
    force = tensor(env.scene['contacts'].data.net_forces_w).norm(dim=-1).sum(-1)
    assert (force < 1e-5).all(), ('QA probe must precede contact', force.tolist())
    measurements = {}
    for name, joint in joints.items():
        m = joint.find('mimic')
        if m is None:
            continue
        follower = q[:, robot.joint_names.index(name)]
        lead = q[:, robot.joint_names.index(m.get('joint'))]
        a, b = float(m.get('multiplier', 1)), float(m.get('offset', 0))
        residual = (follower - a * lead - b).abs().max().item()
        wrong_sign = (follower + a * lead - b).abs().min().item()
        assert residual < .001, (name, residual)
        assert wrong_sign > .01, (name, 'insensitive to gearing sign', wrong_sign)
        if b:
            assert (follower - a * lead + b).abs().min() > .08
            assert (follower - a * lead - b * (180 / 3.141592653589793)).abs().min() > 2.
            assert (follower - a * lead).abs().min() > .04
        measurements[name] = dict(residual=residual, wrong_sign=wrong_sign,
                                  follower=follower.tolist(), leader=lead.tolist())
    for name in leaders:
        delta = q[:, robot.joint_names.index(name)] - q_before[:, robot.joint_names.index(name)]
        assert (delta > .005).all(), (name, 'PD leader failed signed motion', delta.tolist())
    rotations = matrix_from_quat(tensor(robot.data.body_quat_w))
    fk_max = 0.
    for name, joint in joints.items():
        parent = robot.body_names.index(joint.find('parent').get('link'))
        child = robot.body_names.index(joint.find('child').get('link'))
        actual = rotations[:, parent].transpose(-1, -2) @ rotations[:, child]
        rpy = torch.tensor([float(v) for v in joint.find('origin').get('rpy', '0 0 0').split()], device=env.device)
        origin = matrix_from_quat(quat_from_euler_xyz(*rpy.unbind()))
        axis = torch.tensor([float(v) for v in joint.find('axis').get('xyz').split()], device=env.device)
        axis = axis / axis.norm()
        x, y, z = axis.tolist()
        skew = torch.tensor([[0., -z, y], [z, 0., -x], [-y, x, 0.]], device=env.device)
        angle = q[:, robot.joint_names.index(name), None, None]
        expected = origin @ (torch.eye(3, device=env.device) + angle.sin()*skew + (1-angle.cos())*(skew@skew))
        error = (actual - expected).abs().max().item()
        assert error < .005, (name, 'Native axis/frame differs from URDF', error)
        fk_max = max(fk_max, error)
    print('QA_NATIVE_SIGN_OFFSET_FK_PASS', json.dumps(dict(mimics=measurements, fk_max=fk_max,
          leaders=len(leaders), joints=len(joints), contact=force.tolist())), flush=True)
    env.close()
