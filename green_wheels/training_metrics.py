"""Bounded training measurements; no policy, optimizer or task changes."""
import torch


def retain_trace(control, stride, phase, terminal=False):
    if stride < 1:
        raise ValueError('Positive trace stride required')
    return phase != 'train' or terminal or control % stride == 0


def tensor_summary(value):
    value = value.detach().float().flatten()
    if not value.numel() or not bool(torch.isfinite(value).all()):
        raise RuntimeError('Nonfinite or empty training measurement')
    return dict(mean=float(value.mean()), std=float(value.std(unbiased=False)),
                min=float(value.min()), max=float(value.max()))


def gradient_summary(parameters):
    gradients = [p.grad.detach().flatten() for p in parameters if p.grad is not None]
    if not gradients:
        raise RuntimeError('Missing optimizer gradients')
    values = torch.cat(gradients)
    summary = tensor_summary(values)
    summary['norm'] = float(values.norm())
    if not bool(torch.isfinite(values.norm())):
        raise RuntimeError('Nonfinite gradient norm')
    return summary


def rollout_summary(algorithm):
    storage = algorithm.storage
    actions = storage.actions
    return dict(samples=actions.shape[0]*actions.shape[1],
                actions=tensor_summary(actions), action_clip_fraction=float((actions.abs() > 1.).float().mean()),
                advantage=tensor_summary(storage.advantages), returns=tensor_summary(storage.returns),
                values=tensor_summary(storage.values),
                observation=tensor_summary(storage.observations['policy']),
                action_mean=actions.mean((0, 1)).cpu().tolist(),
                action_std=actions.std((0, 1), unbiased=False).cpu().tolist())
