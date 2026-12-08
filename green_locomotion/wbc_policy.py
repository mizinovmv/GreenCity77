"""Native leader-target owner: all25 WBC outputs plus16 wrist/finger targets."""
import numpy as np
from .old_wbc import GreenWBC, load_frozen, NATIVE_JOINT_MAP


class NativeGreenWBC:
    def __init__(self, env, freeze, *, controller_config=None):
        if controller_config is None:
            config, inference, self.provenance = load_frozen(freeze)
        else:
            config, inference, self.provenance = controller_config, None, None
        robot = env.scene['robot']
        self.controller = GreenWBC(config, inference, env.num_envs)
        if env.step_dt != self.controller.period:
            raise ValueError('WBC requires explicit trained20ms period')
        self.native_names = [NATIVE_JOINT_MAP.get(n, n) for n in self.controller.joint_names]
        self.joint_ids = [robot.joint_names.index(n) for n in self.native_names]
        self.leaders = list(env.cfg.actions.joints.joint_names)
        if len(self.leaders) != 41 or not set(self.native_names).issubset(self.leaders):
            raise ValueError('Expected full Green 41 leaders')
        self.action_ids = [self.leaders.index(n) for n in self.native_names]
        indices = [robot.joint_names.index(n) for n in self.leaders]
        self.defaults = robot.data.default_joint_pos.torch.cpu().numpy()[:, indices].copy()
        self.direct = self.defaults.copy()
        self.limits = robot.data.joint_pos_limits.torch.cpu().numpy()[:, indices].copy()
        self.last_targets = self.defaults.copy()
        self.limit_clips = np.zeros(env.num_envs, np.int64)
        self.target_blend = None

    def set_target_response(self, seconds):
        """Set a causal response for each physical drive. Zero uses the immediate target."""
        times = np.asarray(seconds, dtype=np.float32)
        if times.shape != self.last_targets.shape or not np.isfinite(times).all() or np.any(times < 0.):
            raise ValueError('Expected one nonnegative response time per Green drive')
        smooth = times > 0.
        self.target_blend = np.ones_like(times)
        self.target_blend[smooth] = -np.expm1(-self.controller.period / times[smooth])

    def command(self, references, env_ids=None):
        """WBC body refs use source commander convention; wrists/fingers physical radians."""
        body = {n: v for n, v in references.items() if n in self.controller.command_names}
        direct = {n: v for n, v in references.items() if n not in body}
        ids = self.controller._ids(env_ids)
        for name, value in direct.items():
            if name not in self.leaders or name in self.native_names:
                raise ValueError(f'Unknown direct wrist/finger target: {name}')
            if not np.isfinite(value).all():
                raise ValueError('Nonfinite direct target')
        self.controller.command(body, ids)
        for name, value in direct.items():
            self.direct[ids, self.leaders.index(name)] = value

    def reset(self, env_ids=None):
        ids = self.controller._ids(env_ids)
        self.controller.reset(ids)
        self.direct[ids] = self.defaults[ids]
        self.last_targets[ids] = self.defaults[ids]
        self.limit_clips[ids] = 0

    def action(self, env, *, rest_blend=None):
        """Compute physical targets with an optional bounded blend toward a resting arm."""
        return self.finish_targets(env, self.prepare_targets(env), rest_blend=rest_blend)

    def prepare_targets(self, env):
        robot = env.scene['robot']
        inputs = {'dof_pos': robot.data.joint_pos.torch.cpu().numpy()[:, self.joint_ids],
                  'dof_vel': robot.data.joint_vel.torch.cpu().numpy()[:, self.joint_ids],
                  'projected_gravity': robot.data.projected_gravity_b.torch.cpu().numpy(),
                  'base_ang_vel': robot.data.root_ang_vel_b.torch.cpu().numpy()}
        targets = self.direct.copy()
        targets[:, self.action_ids] = self.controller.step(inputs)
        return targets

    def finish_targets(self, env, targets, *, rest_blend=None):
        import torch

        clipped = np.clip(targets, self.limits[:, :, 0], self.limits[:, :, 1])
        self.limit_clips += np.any(clipped != targets, axis=1)
        if self.target_blend is not None:
            # Preserve the trained actor's action history and shape the physical drive request.
            approached = self.last_targets + self.target_blend * (clipped - self.last_targets)
            clipped = np.where(self.target_blend < 1., approached, clipped)
        if rest_blend is not None:
            resident, joints, amount = rest_blend
            request = clipped[resident, joints]
            clipped[resident, joints] = request + amount * (self.defaults[resident, joints] - request)
        self.last_targets[:] = clipped
        return torch.as_tensor(clipped, device=env.device)
