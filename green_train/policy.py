"""Start one trainable policy from the exact weights of the original Green network."""
from collections import deque
from hashlib import sha256
from io import BytesIO

import numpy as np

HIDDEN_DIMS = (2048, 1024, 1024, 512, 256)
WBC_OBS, WBC_ACTIONS = 116, 25


def extract_mlp(graph):
    """Read normalization and affine layers from the pinned ONNX graph, failing on any other shape."""
    from onnx import numpy_helper
    tensors = {item.name: numpy_helper.to_array(item) for item in graph.initializer}
    mean, std, layers, activations = None, None, [], 0
    for node in graph.node:
        if node.op_type == 'Sub':
            mean = next(tensors[name] for name in node.input if name in tensors)
        elif node.op_type == 'Div':
            std = next(tensors[name] for name in node.input if name in tensors)
        elif node.op_type == 'Gemm':
            attributes = {item.name: item for item in node.attribute}
            if attributes.get('transB') is None or attributes['transB'].i != 1:
                raise ValueError('Expected Gemm with transB=1')
            layers.append((tensors[node.input[1]].copy(), tensors[node.input[2]].copy()))
        elif node.op_type == 'Elu':
            activations += 1
        else:
            raise ValueError(f'Unexpected ONNX operator: {node.op_type}')
    shapes = [weight.shape for weight, _ in layers]
    expected = list(zip((*HIDDEN_DIMS, WBC_ACTIONS), (WBC_OBS, *HIDDEN_DIMS)))
    if mean is None or std is None or shapes != expected or activations != len(HIDDEN_DIMS):
        raise ValueError('Unexpected Green network structure')
    return np.asarray(mean).reshape(-1), np.asarray(std).reshape(-1), layers


def widen_input(weight, extra):
    """Append zero weights, so new inputs have no effect until training changes them."""
    if extra < 0:
        raise ValueError('extra must not be negative')
    return np.concatenate((weight, np.zeros((weight.shape[0], extra), weight.dtype)), axis=1)


def build_actor(graph, extra_obs=0):
    """Return a torch actor equal to the ONNX policy for any value of the extra inputs."""
    import torch
    from torch import nn
    mean, std, layers = extract_mlp(graph)

    class UnifiedActor(nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer('mean', torch.as_tensor(mean, dtype=torch.float32))
            self.register_buffer('std', torch.as_tensor(std, dtype=torch.float32))
            modules = []
            for index, (weight, bias) in enumerate(layers):
                source = widen_input(weight, extra_obs) if index == 0 else weight
                layer = nn.Linear(source.shape[1], source.shape[0])
                layer.weight.data.copy_(torch.as_tensor(source, dtype=torch.float32))
                layer.bias.data.copy_(torch.as_tensor(bias, dtype=torch.float32))
                modules.append(layer)
                if index < len(layers) - 1:
                    modules.append(nn.ELU())
            self.mlp = nn.Sequential(*modules)

        def forward(self, obs):
            wbc = (obs[..., :WBC_OBS] - self.mean) / self.std
            return self.mlp(torch.cat((wbc, obs[..., WBC_OBS:]), dim=-1))

    return UnifiedActor()


def attach_unified_actor(policy, env, checkpoint, ground_height, history_frames=0):
    """Drive Green's native joint interface with one exported actor and a terrain height scan."""
    import torch
    from isaaclab.utils.math import euler_xyz_from_quat
    from .terrain import known_ground_scan, scan_grid

    weights = checkpoint.read_bytes()
    actor = torch.jit.load(BytesIO(weights), map_location=env.device).eval()
    robot = env.scene['robot']
    pelvis = robot.body_names.index('pelvis_link')
    grid = scan_grid(env.device)
    history = deque((torch.zeros((1, WBC_OBS), device=env.device) for _ in range(history_frames)),
                    maxlen=history_frames)

    def infer(observations):
        pose = robot.data.body_link_pose_w.torch[0, pelvis]
        yaw = euler_xyz_from_quat(pose[None, 3:])[2][0]
        scan = known_ground_scan(pose[:3], yaw, ground_height, grid).nan_to_num(0.)
        current = torch.as_tensor(observations, device=env.device)
        inputs = torch.cat((current, scan, *history), dim=1)
        if history_frames:
            history.append(current.clone())
        return actor(inputs).clamp(-10., 10.).cpu().numpy()

    policy.controller.inference = infer
    return sha256(weights).hexdigest()
