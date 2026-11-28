"""Track alternating foot contacts at the native motor's control rate."""

import torch


WIDTH = 4


class StepClock:
    def __init__(self, count, device, dt=.02):
        self.dt = dt
        self.touch = torch.zeros((count, 2), dtype=torch.bool, device=device)
        self.state = torch.zeros((count, WIDTH), device=device)

    def restore(self, state, contact_age):
        self.state.copy_(state)
        self.touch.copy_(contact_age > .005)

    def update(self, contact_age, walking):
        contact = contact_age > .005
        onset = contact & ~self.touch
        self.touch.copy_(contact)
        elapsed = (self.state[:, 0] + self.dt).clamp_max(1.7)
        gap, previous, count = self.state[:, 1:].unbind(dim=1)
        side = onset[:, 0].float() - onset[:, 1].float()
        touchdown = walking & (side != 0.)
        restart = touchdown & ((previous == 0.) | (elapsed > 1.48))
        step = touchdown & (side != previous) & ~restart & (elapsed >= .17)
        landing = restart | step
        average = torch.where(count > 0., .67 * gap + .33 * elapsed, elapsed)
        period = torch.where(restart, 0., torch.where(step, average, gap))
        next_count = torch.where(restart, 0., count + .5 * step).clamp_max(1.)
        next_side = torch.where(landing, side, previous)
        next_elapsed = torch.where(landing, 0., elapsed)
        updated = torch.stack((next_elapsed, period, next_side, next_count), 1)
        self.state.copy_(torch.where(walking[:, None], updated, 0.))
        return self.state


def walking_mask(feedback):
    return (feedback[:, 24:26].sum(1) > .5) & (feedback[:, 82] >= .19)
