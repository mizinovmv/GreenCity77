"""Candidate pure numerical world-frame IK port; no simulator handles or callbacks."""
import hashlib
from pathlib import Path
import torch
from green_task.scope import callable_id, digest


class SealedIKPort:
    """Owned-source candidate boundary, requiring independent review before approval.

    Input: q[N], preceding desired joints[N], current link pose W[7], goal link pose W[7], link Jacobian
    W[6,7], projected gravity x and root angular velocity y. Quaternion convention
    follows pinned Lab. Only bounded robot joint position targets leave this port.
    """
    def __init__(self, lower, upper, initial, arm_ids, balance_ids=()):
        self.lower, self.upper = lower.detach().clone(), upper.detach().clone()
        self.initial = initial.detach().clone()
        self.balance_ids = tuple(int(i) for i in balance_ids)
        self.arm_ids = tuple(int(i) for i in arm_ids)
        assert len(self.arm_ids) == 7 and len(set(self.arm_ids)) == 7
        assert torch.isfinite(self.lower).all() and torch.isfinite(self.upper).all()
        assert all(0 <= i < self.initial.numel() for i in (*self.arm_ids, *self.balance_ids))
        assert self.lower.ndim == 1 and self.initial.shape == self.lower.shape == self.upper.shape
        assert torch.isfinite(self.initial).all() and (self.lower < self.upper).all()
        self.initial_digest = self.fingerprint()

    def fingerprint(self):
        from isaaclab.controllers import DifferentialIKController, DifferentialIKControllerCfg
        assert set(vars(self)) <= {'lower', 'upper', 'initial', 'arm_ids', 'balance_ids', 'initial_digest'}
        assert all(type(v) is torch.Tensor for v in (self.lower, self.upper, self.initial))
        assert type(self.arm_ids) is tuple and all(type(v) is int for v in self.arm_ids)
        assert type(self.balance_ids) is tuple and all(type(v) is int for v in self.balance_ids)
        tensors = {k: hashlib.sha256(v.cpu().contiguous().numpy().tobytes()).hexdigest()
                   for k, v in [('lower', self.lower), ('upper', self.upper), ('initial', self.initial)]}
        return digest(dict(kind='candidate_world_link_dls', source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            compute=callable_id(DifferentialIKController.compute), command=callable_id(DifferentialIKController.set_command),
            config=callable_id(DifferentialIKControllerCfg), tensors=tensors, arm_ids=self.arm_ids, balance_ids=self.balance_ids,
            method='dls', lambda_val=.05, max_joint_increment=.005, frozen_vendor_trust=True))

    def targets(self, observation):
        from isaaclab.controllers import DifferentialIKController, DifferentialIKControllerCfg
        assert self.fingerprint() == self.initial_digest, 'IK source/configuration/bounds changed'
        assert type(observation) is torch.Tensor and observation.ndim == 2
        n = self.initial.numel()
        assert observation.shape[1] == 2*n + 14 + 42 + 2 and torch.isfinite(observation).all()
        with torch.inference_mode():
            values = observation.detach().clone()
            q, previous = values[:, :n], values[:, n:2*n]
            assert ((previous >= self.lower) & (previous <= self.upper)).all()
            current, goal = values[:, 2*n:2*n+7], values[:, 2*n+7:2*n+14]
            jacobian = values[:, 2*n+14:2*n+56].reshape(-1, 6, 7)
            assert ((current[:, 3:].norm(dim=1)-1).abs() < 1e-3).all()
            assert ((goal[:, 3:].norm(dim=1)-1).abs() < 1e-3).all()
            cfg = DifferentialIKControllerCfg(command_type='pose', use_relative_mode=False,
                ik_method='dls', ik_params={'lambda_val': .05})
            controller = DifferentialIKController(cfg, num_envs=values.shape[0], device=str(values.device))
            controller.set_command(goal)
            target_arm = controller.compute(current[:, :3], current[:, 3:], jacobian, q[:, self.arm_ids])
            result = self.initial.repeat(values.shape[0], 1)
            increment = target_arm - q[:, self.arm_ids]
            # Preserve the resolved IK direction; independent clipping changes it.
            largest = increment.abs().amax(dim=1,keepdim=True).clamp_min(1e-12)
            increment *= (.005/largest).clamp_max(1.)
            result[:, self.arm_ids] = previous[:, self.arm_ids] + increment
            if self.balance_ids:
                result[:, self.balance_ids] += .8 * values[:, -2:-1] + .15 * values[:, -1:]
            result = result.maximum(self.lower).minimum(self.upper)
            assert torch.isfinite(result).all() and ((result >= self.lower) & (result <= self.upper)).all()
            return result
