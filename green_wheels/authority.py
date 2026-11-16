"""Free-base local position-command experiment; never a policy or stand acceptance."""
import json
from pathlib import Path
import torch


def install_mechanics(audit):
    from isaaclab.utils.math import quat_apply
    env, robot = audit.env, audit.robot
    original = audit.sample
    stream = Path('mechanics.jsonl').open('w', buffering=1)

    def sample(fallen):
        pose = robot.data.body_link_pose_w.torch
        coms = pose[:, :, :3] + quat_apply(pose[:, :, 3:], robot.data.body_com_pose_b.torch[:, :, :3])
        mass = robot.data.body_mass.torch
        com = (coms*mass[:, :, None]).sum(1)/mass.sum(1, keepdim=True)
        wheels = pose[:, audit.bodies, :3]
        values = dict(com_w=com, com_relative_axle=com-wheels.mean(1), wheel_centres=wheels,
                      root_velocity_b=robot.data.root_lin_vel_b.torch,
                      root_angular_velocity_b=robot.data.root_ang_vel_b.torch,
                      targets=robot.data.joint_pos_target.torch)
        if env.green_balance_objective == 'lateral-v1':
            from .rl_task import recovery
            score, costs = recovery(env)
            values.update(balance_score=score, **{'balance_cost_'+k: v for k, v in costs.items()})
        assert all(bool(torch.isfinite(v).all()) for v in values.values())
        stream.write(json.dumps(dict(phase=getattr(env, 'green_phase', 'debug'), control=audit.controls,
            **{k: v.detach().cpu().tolist() for k, v in values.items()}))+'\n')
        original(fallen)
    audit.sample = sample
    return stream


def measure_authority(wrapped, audit, seed):
    """Identical initial reset per arm; ±0.075rad through actual action manager, 200ms."""
    from .rl_audit import save
    env, robot = audit.env, audit.robot
    names = env.green_embodiment.action_config.joints.joint_names
    channels = [name for name in names if name.endswith(('hip_roll_joint', 'ankle_roll_joint'))]
    arms = [(None, 0.)] + [(name, sign*.5) for name in channels for sign in (-1., 1.)]
    reference = None
    result = dict(scope=__doc__, arms=[], controls_per_arm=20,
                  absent_channels='No waist roll/pitch joint; torso_yaw_joint only', optimizer_updates=0)
    with torch.inference_mode():
        for number, (name, residual) in enumerate(arms):
            env.seed(seed)
            wrapped.reset()
            initial = {key: getattr(robot.data, key).torch.clone() for key in
                       ('root_state_w', 'joint_pos', 'joint_vel')}
            if reference is None:
                reference = initial
            errors = {k: float((v-reference[k]).abs().max()) for k, v in initial.items()}
            assert max(errors.values()) == 0., errors
            env.green_phase = f'authority-{number}'
            action = torch.zeros((env.num_envs, 43), device=env.device)
            if name:
                action[:, names.index(name)] = residual
            done_count = torch.zeros(env.num_envs, dtype=torch.long, device=env.device)
            for _ in range(20):
                _, _, done, _ = wrapped.step(action)
                done_count += done.long()
            result['arms'].append(dict(phase=env.green_phase, channel=name, action=residual,
                initial_errors=errors, terminal_counts=done_count.cpu().tolist()))
    save('authority.json', result)
    return result
