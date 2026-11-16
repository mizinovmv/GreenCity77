"""Latched physical failures: exploration may fail, never become a success or timeout."""
import torch


class SubstepFailures:
    def __init__(self, num_envs, device):
        self.speed = torch.zeros(num_envs, dtype=torch.bool, device=device)
        self.mimic = torch.zeros_like(self.speed)

    @property
    def failed(self):
        return self.speed | self.mimic

    def observe(self, q, dq, limits, mimics):
        if not bool(torch.isfinite(q).all() & torch.isfinite(dq).all()):
            raise RuntimeError('Nonfinite native state cannot form a valid RL transition')
        before = self.failed.clone()
        self.speed |= (dq.abs() > limits + .001).any(-1)
        for follower, leader, gearing, offset in mimics:
            self.mimic |= (q[:, follower] - gearing*q[:, leader] - offset).abs() >= .05
        return self.failed & ~before

    def snapshot(self):
        return {name: value.to(torch.int8).cpu().numpy().copy() for name, value in
                (('failure_speed', self.speed), ('failure_mimic', self.mimic))}

    def timeouts(self, expired):
        return expired & ~self.failed

    def reset(self, ids):
        self.speed[ids] = False
        self.mimic[ids] = False


def install(env):
    """Latch each 1ms event; manager terminates at the next 10ms control boundary.

    Remaining scheduled substeps use the same commands and physics. No states or actions
    are changed here. A nonfinite state remains a fatal error, never a sanitized sample.
    """
    import json
    from pathlib import Path
    import warp as wp
    robot = env.scene['robot']
    order = robot.joint_ordering
    indices = list(order.user_to_backend_indices) if order else list(range(robot.num_joints))
    assert [robot.backend_joint_names[i] for i in indices] == list(robot.joint_names)
    mimics = [(robot.joint_names.index(j.get('name')),
               robot.joint_names.index(j.find('mimic').get('joint')),
               float(j.find('mimic').get('multiplier', 1)), float(j.find('mimic').get('offset', 0)))
              for j in env.green_embodiment.source.findall('joint') if j.find('mimic') is not None]
    state = env.green_failures = SubstepFailures(env.num_envs, env.device)
    original = env.sim.step
    log = Path('failure-substeps.jsonl').open('w', buffering=1)
    env.green_failure_log = log
    substep = 0
    def read(value):
        return value if isinstance(value, torch.Tensor) else wp.to_torch(value)
    def step(*args, **kwargs):
        nonlocal substep
        original(*args, **kwargs)
        q = read(robot.root_view.get_dof_positions())[:, indices]
        dq = read(robot.root_view.get_dof_velocities())[:, indices]
        try:
            fresh = state.observe(q, dq, robot.data.joint_vel_limits.torch, mimics)
        except RuntimeError:
            log.write(json.dumps(dict(substep=substep, nonfinite_fatal=True,
                q=q.cpu().tolist(), dq=dq.cpu().tolist()))+'\n')
            raise
        for i in fresh.nonzero().flatten().tolist():
            log.write(json.dumps(dict(substep=substep, env=i, age_before=int(env.episode_length_buf[i]),
                speed_failure=bool(state.speed[i]), mimic_failure=bool(state.mimic[i]),
                q=q[i].cpu().tolist(), dq=dq[i].cpu().tolist(),
                limits=robot.data.joint_vel_limits.torch[i].cpu().tolist(),
                termination='latched; true termination at next control boundary, no timeout bootstrap',
                max_remaining_physics_substeps=env.cfg.decimation-1))+'\n')
        substep += 1
    env.sim.step = step
