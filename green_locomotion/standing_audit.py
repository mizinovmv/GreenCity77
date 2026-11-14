"""Read-only standing telemetry; persist failed checks before raising."""
import json
import os
from pathlib import Path


def record(path, report):
    report['walking_acceptance'] = False
    Path(path).write_text(json.dumps(report, indent=2))
    if not report['finite_state'] or not report['upper_neutral_verified']:
        raise RuntimeError('Standing runtime check failed; diagnostic retained')


def attach(env, cfg):
    import torch
    robot = env.scene['robot']
    upper = [robot.joint_names.index(n) for n in cfg.actions.joints.joint_names
             if not any(group in n for group in ('hip', 'knee', 'ankle'))]
    caps = torch.tensor([cfg.scene.robot.actuators[n].effort_limit_sim for n in robot.joint_names], device=env.device)
    assert torch.allclose(robot.data.joint_effort_limits.torch, caps.expand_as(robot.data.joint_effort_limits.torch))
    report = {'pid': os.getpid(), 'num_envs': env.num_envs, 'bodies': robot.num_bodies,
              'dofs': robot.num_joints, 'actions': env.action_manager.total_action_dim,
              'dt': cfg.sim.dt, 'decimation': cfg.decimation, 'steps': 0, 'fallen_samples': 0,
              'native_effort_caps_verified': True}
    original = env.step

    def checked(actions):
        result = original(actions)
        report['steps'] += 1
        report['finite_state'] = all(bool(torch.isfinite(t).all()) for t in
            (robot.data.body_link_pose_w.torch, robot.data.joint_pos.torch, robot.data.joint_vel.torch, result[1]))
        delta = (robot.data.joint_pos_target.torch[:, upper] - robot.data.default_joint_pos.torch[:, upper]).abs()
        report['upper_neutral_verified'] = float(delta.max()) < 1e-6
        report['fallen_samples'] += int(env.green_sample[2].sum())
        record('standing-runtime.json', report)
        return result

    env.step = checked
    return env
