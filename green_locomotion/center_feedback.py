"""Causal joint-center motion measurements for the shared motor."""

import math

import torch

from .human_motion import joint_ids


WIDTH = 26
DT = .02
RATE_BLEND = 1. - math.exp(-DT / .045)


def center_indices(names):
    centers = joint_ids(names)
    for axis, part in ((0, "hip"), (3, "shoulder")):
        centers[axis] = [names.index(f"{side}_{part}_pitch_link") for side in ("left", "right")]
    return centers


def unit(value):
    return value / value.norm(dim=-1, keepdim=True).clamp_min(1e-7)


def wrap(angle):
    return torch.atan2(angle.sin(), angle.cos())


def anatomy(points):
    hip, knee, ankle, shoulder, elbow, wrist = points.unbind(dim=-3)
    left = hip[..., 0, :] - hip[..., 1, :]
    left = unit(torch.cat((left[..., :2], torch.zeros_like(left[..., 2:3])), dim=-1))
    forward = torch.stack((left[..., 1], -left[..., 0], torch.zeros_like(left[..., 0])), dim=-1)
    thigh, shin = unit(knee - hip), unit(ankle - knee)
    arm, forearm = unit(elbow - shoulder), unit(wrist - elbow)
    forward_side = forward.unsqueeze(-2)
    arm_pitch = torch.atan2((arm * forward_side).sum(-1), -arm[..., 2])
    thigh_pitch = torch.atan2((thigh * forward_side).sum(-1), -thigh[..., 2])
    arm_out = (arm * left.unsqueeze(-2)).sum(-1).clamp(-1., 1.).asin() * arm.new_tensor([1., -1.])
    flexion = (arm * forearm).sum(-1).clamp(-1., 1.).acos()
    knee_angle = (thigh * shin).sum(-1).clamp(-1., 1.).acos()
    spine = shoulder.mean(dim=-2) - hip.mean(dim=-2)
    across = shoulder[..., 0, :] - shoulder[..., 1, :]
    lean = torch.atan2((spine * forward).sum(-1), spine[..., 2])
    twist = torch.atan2(-(across * forward).sum(-1), (across * left).sum(-1))
    q = torch.cat((arm_pitch, arm_out, flexion, thigh_pitch, knee_angle, lean[..., None], twist[..., None]), -1)
    leg = ((knee - hip).norm(dim=-1) + (ankle - knee).norm(dim=-1)).mean(dim=-1).clamp_min(.10)
    feet = ankle[..., 0, :] - ankle[..., 1, :]
    stride = (feet * forward).sum(-1) / leg
    return q, stride.unsqueeze(-1)


class CenterFeedback:
    def __init__(self, points):
        angles, stride = anatomy(points)
        self.state = torch.cat((angles, torch.zeros_like(angles), stride, torch.zeros_like(stride)), dim=-1)

    def restore(self, state):
        self.state.copy_(state)

    def observe(self, points):
        q, stride = anatomy(points)
        previous = self.state
        rate = torch.lerp(previous[..., 12:24], wrap(q - previous[..., :12]) / DT, RATE_BLEND)
        stride_rate = torch.lerp(previous[..., 25:26], (stride - previous[..., 24:25]) / DT, RATE_BLEND)
        self.state = torch.cat((q, rate, stride, stride_rate), dim=-1)
        return self.state


def recorded_feedback(points, first=None):
    """Align the saved post-step markers with the following pre-step action."""
    tracker = CenterFeedback(points[0])
    if first is not None:
        tracker.restore(first)
    values = [tracker.state.clone()]
    for frame in points[:-1]:
        values.append(tracker.observe(frame))
    return torch.stack(values)
