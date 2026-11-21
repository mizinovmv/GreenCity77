"""One validated command path for velocity, pose and all 41 Green leader joints."""
import numpy as np

from .old_wbc import NATIVE_JOINT_MAP

VELOCITY_BOUNDS = {'lin_vel_x': (-1.5, 1.5), 'lin_vel_y': (-1., 1.), 'lin_vel_z': (0., 0.),
                   'ang_vel_x': (0., 0.), 'ang_vel_y': (0., 0.), 'ang_vel_z': (-2., 2.)}
POSE_BOUNDS = {'root_height': (.6, 1.), 'roll': (-.5, .5), 'pitch': (-.5, .5), 'yaw': (-3.14, 3.14)}


def attach_direct_targets(policy, measure, integral_gain=.1, bias_limit=.1):
    """Let selected leader joints follow targets, with a bounded bias against friction and gravity sag."""
    targets, bias = {}, {}
    base_action = policy.action

    def action(env):
        output = base_action(env)
        for name in set(bias) - set(targets):
            del bias[name]
        for name, value in targets.items():
            bias[name] = float(np.clip(bias.get(name, 0.) + integral_gain * (value - measure(name)), -bias_limit, bias_limit))
            low, high = policy.limits[0, policy.leaders.index(name)]
            output[:, policy.leaders.index(name)] = float(np.clip(value + bias[name], low, high))
        return output

    policy.action = action
    return targets


class WholeBodyCommand:
    def __init__(self, policy):
        self.policy = policy
        self.controller = policy.controller
        self.leaders = {name: index for index, name in enumerate(policy.leaders)}
        self.to_wbc = {native: source for source, native in NATIVE_JOINT_MAP.items()}
        names = self.controller.joint_names
        self.ankles = {}
        for side in ('left', 'right'):
            pair = [names.index(f'{side}_ankle_{axis}_crank_joint') for axis in ('u', 'b')]
            self.ankles[side] = (pair, self.controller.j2m[np.ix_(pair, pair)])

    @staticmethod
    def _value(name, value, count):
        array = np.asarray(value)
        if array.dtype.kind not in 'iuf' or array.shape not in ((), (count,)):
            raise ValueError(f'{name} must be a number or one number per selected environment')
        array = array.astype(np.float32)
        if not np.isfinite(array).all():
            raise ValueError(f'{name} must be finite')
        return array

    def _bounded(self, section, bounds, count):
        result = {}
        for name, value in (section or {}).items():
            if name not in bounds:
                raise ValueError(f'Unknown command: {name}')
            array = self._value(name, value, count)
            low, high = bounds[name]
            if np.any(array < low) or np.any(array > high):
                raise ValueError(f'{name} is outside [{low}, {high}]')
            result[name] = array
        return result

    def apply(self, velocity=None, pose=None, joints=None, env_ids=None):
        """Validate everything first, so a rejected command changes no target."""
        ids = self.controller._ids(env_ids)
        count = len(ids)
        references = {**self._bounded(velocity, VELOCITY_BOUNDS, count), **self._bounded(pose, POSE_BOUNDS, count)}
        physical = {}
        for name, value in (joints or {}).items():
            if name not in self.leaders:
                raise ValueError(f'Unknown leader joint: {name}')
            array = self._value(name, value, count)
            limits = self.policy.limits[ids, self.leaders[name]]
            if np.any(array < limits[:, 0]) or np.any(array > limits[:, 1]):
                raise ValueError(f'{name} is outside its joint limit')
            physical[name] = array
        for side, (pair, block) in self.ankles.items():
            names = [f'{side}_ankle_pitch_joint', f'{side}_ankle_roll_joint']
            if not any(name in physical for name in names):
                continue
            current = self.controller.reference()[ids][:, pair]
            values = np.stack([np.broadcast_to(physical.pop(name, current[:, axis]), (count,))
                               for axis, name in enumerate(names)], axis=1)
            crank = values @ block.T
            references[f'{side}_ankle_u_crank_joint'] = crank[:, 0]
            references[f'{side}_ankle_b_crank_joint'] = crank[:, 1]
        for name, value in physical.items():
            references[self.to_wbc.get(name, name)] = value
        self.policy.command(references, ids)
        return references
