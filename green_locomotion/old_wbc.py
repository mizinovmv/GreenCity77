"""Vectorized numerical port of authorized RLControllerZestAP3Open.

No old scene/runtime imports. References retain the source command (motor) convention,
including M2J in open mode; measured/open targets stay in physical joint space.
"""
import hashlib
import json
from pathlib import Path
import numpy as np

MODEL_SHA = '2de5f4908730bd5a243b7c6319923e38869e541bc3ba61d847ab7671ab6c0c75'
NATIVE_JOINT_MAP = {f'{side}_{old}_joint': f'{side}_{new}_joint'
                    for side in ('left', 'right') for old, new in
                    [('knee_crank', 'knee_pitch'), ('ankle_u_crank', 'ankle_pitch'), ('ankle_b_crank', 'ankle_roll')]}

CONFIG_SHA = '3f69ace3e5fe65b59499b579d12376229942a2d08388e97efe3fb0942a9bdfb7'


def load_controller_config(directory):
    """Read the pinned joint and observation layout without loading any actor."""
    import yaml

    data = (Path(directory) / 'config.yaml').read_bytes()
    if hashlib.sha256(data).hexdigest() != CONFIG_SHA:
        raise ValueError('Unexpected Green controller configuration')
    return yaml.safe_load(data)


def load_frozen(directory):
    """Verify external artifacts; change ONNX IO batch labels only, in memory."""
    import onnx
    import onnxruntime as ort
    directory = Path(directory)
    manifest = json.loads((directory / 'provenance.json').read_text())
    for name, digest in manifest['sha256'].items():
        path = directory / name
        if path.resolve().is_relative_to(directory.resolve()) is False:
            raise ValueError('Frozen source path escapes bundle')
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'Frozen artifact changed: {name}')
    for name, digest in [('body_latest.onnx', MODEL_SHA), ('config.yaml', CONFIG_SHA)]:
        if manifest['sha256'].get(name) != digest:
            raise ValueError(f'Unapproved original WBC artifact: {name}')
    config = load_controller_config(directory)
    graph = onnx.load(str(directory / 'body_latest.onnx'))
    if len(graph.graph.input) != 1 or len(graph.graph.output) != 1:
        raise ValueError('Expected original 116 -> 25 single-port model')
    for port, width in [(graph.graph.input[0], 116), (graph.graph.output[0], 25)]:
        dims = port.type.tensor_type.shape.dim
        if len(dims) != 2 or dims[1].dim_value != width:
            raise ValueError('Unexpected model dimensions')
        dims[0].ClearField('dim_value')
        dims[0].dim_param = 'num_envs'
    onnx.checker.check_model(graph)
    options = ort.SessionOptions()
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    session = ort.InferenceSession(graph.SerializeToString(), sess_options=options,
                                  providers=['CPUExecutionProvider'])
    return config, lambda obs: session.run(None, {session.get_inputs()[0].name: obs})[0], manifest


class GreenWBC:
    """One independent row per environment; named references, step, selected reset."""
    def __init__(self, config, inference, num_envs, *, closed=False):
        if num_envs < 1:
            raise ValueError('num_envs must be positive')
        self.cfg, self.inference, self.num_envs, self.closed = config, inference, num_envs, closed
        self.joint_names = list(config['joint_order'])
        self.command_names = list(config['commands']['names'])
        control, observation = config['control'], config['observation']
        if (len(self.joint_names) != 25 or observation['num_obs_hist'] != 1 or observation['noise'] is not None
                or control['control_type'] != 'P' or control['limit_actions_by_torque'] or control['use_lpf']):
            raise ValueError('Port supports the pinned ZEST residual controller configuration only')
        self.period = float(config['sim']['dt']) * control['decimation']
        self.obs_default = self._ordered(config['init_state']['obs_default_joint_angles'])
        self.act_default = self._ordered(config['init_state']['act_default_joint_angles'])
        self.action_scale = self._ordered(control['action_scale'])
        self.j2m = np.eye(25, dtype=np.float32)
        for side, signs in [('left', (-1., 1.)), ('right', (1., -1.))]:
            u, b = [self.joint_names.index(f'{side}_ankle_{axis}_crank_joint') for axis in ('u', 'b')]
            self.j2m[np.ix_([u, b], [u, b])] = [[.957, signs[0] * .826], [.957, signs[1] * .826]]
        self.m2j = np.linalg.inv(self.j2m).astype(np.float32)
        self.commands = np.zeros((num_envs, len(self.command_names)), np.float32)
        self.actions = np.zeros((num_envs, 25), np.float32)
        self.last_obs = np.zeros((num_envs, 116), np.float32)
        self.last_target = np.zeros((num_envs, 25), np.float32)
        self.reset()

    def _ordered(self, values):
        return np.asarray([values[n] for n in self.joint_names], np.float32)

    def _ids(self, env_ids):
        ids = np.arange(self.num_envs) if env_ids is None else np.asarray(env_ids)
        if ids.ndim != 1 or ids.dtype.kind not in 'iu' or np.any(ids < 0) or np.any(ids >= self.num_envs):
            raise ValueError('env_ids must be valid integer indices')
        return ids

    def command(self, references, env_ids=None):
        ids = self._ids(env_ids)
        staged = self.commands[ids].copy()
        for name, value in references.items():
            index = self.command_names.index(name)
            value = np.asarray(value, np.float32)
            if not np.isfinite(value).all():
                raise ValueError('Nonfinite WBC reference')
            staged[:, index] = np.clip(value, *self.cfg['commands']['ranges'][name])
        self.commands[ids] = staged

    def reset(self, env_ids=None):
        ids = self._ids(env_ids)
        self.commands[ids] = 0
        self.command(self.cfg['commands']['defaults'], ids)
        self.actions[ids] = 0
        self.last_obs[ids] = 0
        self.last_target[ids] = 0

    def reference(self):
        indices = [self.command_names.index(n) for n in self.joint_names]
        return self.commands[:, indices] @ self.m2j.T

    def observe(self, measurements):
        """Build the 116-value policy observation without changing controller state."""
        sizes = {'dof_pos': 25, 'dof_vel': 25, 'projected_gravity': 3, 'base_ang_vel': 3}
        values = {k: np.asarray(measurements[k], np.float32).copy() for k in sizes}
        if any(v.shape != (self.num_envs, sizes[k]) or not np.isfinite(v).all() for k, v in values.items()):
            raise ValueError('Invalid batched WBC measurement')
        if self.closed:
            for name in ('dof_pos', 'dof_vel'):
                values[name] = values[name] @ self.m2j.T
        def commands(names):
            return self.commands[:, [self.command_names.index(n) for n in names]]
        roll, pitch = commands(['roll', 'pitch']).T
        gravity = np.stack((np.sin(pitch), -np.sin(roll) * np.cos(pitch), -np.cos(roll) * np.cos(pitch)), axis=1)
        ref = self.reference()
        values.update(ref_dof_pos=ref, ref_base_position_z=commands(['root_height']),
                      ref_base_lin_vel=commands(['lin_vel_x', 'lin_vel_y', 'lin_vel_z']),
                      ref_base_ang_vel=commands(['ang_vel_x', 'ang_vel_y', 'ang_vel_z']),
                      ref_projected_gravity=gravity, actions=self.actions.copy())
        values['dof_pos'] -= self.obs_default
        observation = self.cfg['observation']
        packed = []
        for name in observation['order']:
            value = values[name] * observation['scale'][name]
            clip = observation['clip']
            clip = clip[name] if isinstance(clip, dict) else clip
            bounds = clip if isinstance(clip, list) else [-clip, clip]
            packed.append(np.clip(value, *bounds))
        return np.concatenate(packed, axis=1).astype(np.float32)

    def apply(self, obs, raw):
        """Turn one raw network action into joint targets and advance controller state."""
        raw = np.asarray(raw, np.float32)
        if raw.shape != self.actions.shape or not np.isfinite(raw).all():
            raise ValueError('Invalid WBC inference output')
        actions = np.clip(raw, -self.cfg['control']['clip_actions'], self.cfg['control']['clip_actions'])
        target = actions * self.action_scale + self.act_default + self.reference()
        if self.closed:
            target = target @ self.j2m.T
        self.last_obs[:] = obs
        self.actions[:] = actions
        self.last_target[:] = target
        return target.copy()

    def step(self, measurements):
        obs = self.observe(measurements)
        return self.apply(obs, self.inference(obs))
