"""Fit bilateral foot placement and stance torque for a motion-trained shared actor."""

import argparse
from pathlib import Path

import torch
from torch import nn


class ContactBalance(nn.Module):
    def __init__(self, actor):
        super().__init__()
        self.actor = actor
        self.register_buffer("calibration", torch.zeros(10))
        self.register_buffer("run_tracking", torch.zeros(7))
        self.register_buffer("kick_tracking", torch.zeros(7))
        self.register_buffer("carriage", torch.zeros(6))

    def forward(self, x, command, feedback):
        f = feedback[:, :50]
        k = feedback[:, 50:] if feedback.size(1) == 60 else self.calibration.expand(len(f), -1)
        base = self.actor(x, command, f)
        stance = (f[:, 48:50] / 0.045).clamp(0.0, 1.0)
        lead = torch.tanh(2.8 * f[:, 43:44])
        yaw = f[:, 47:48]
        lateral = f[:, 46:47]
        compression = torch.sin(torch.pi * ((f[:, 48:50] - 0.015) / 0.20).clamp(0.0, 1.0)).square()
        thrust = torch.sin(torch.pi * ((f[:, 48:50] - 0.105) / 0.17).clamp(0.0, 1.0)).square()
        roll = lateral * (k[:, 0:1] * (1.0 - stance) - k[:, 1:2] * stance)
        rotation = yaw * (k[:, 2:3] * (1.0 - stance) - k[:, 3:4] * stance)
        bend = (compression * k[:, 4:5] - thrust * k[:, 5:6]) / 0.428
        ankle = thrust * k[:, 6:7] / 0.198
        side = torch.cat((lead, -lead), 1)
        hip = -0.47 * bend + side * k[:, 7:8] - k[:, 8:9]
        knee = bend - side * k[:, 9:10]
        delta = torch.zeros_like(base)
        delta[:, 0:12:6] = hip
        delta[:, 1:12:6] = roll
        delta[:, 2:12:6] = rotation
        delta[:, 3:12:6] = knee
        delta[:, 4:12:6] = ankle
        delta[:, 5:12:6] = ankle
        gate = f[:, 25:26] * ((f[:, 42:43] - 0.6) / 1.2).clamp(0.0, 1.0)
        base = base + gate * delta
        track = self.run_tracking[None, :] * f[:, 25:26] + self.kick_tracking[None, :] * f[:, 26:27]
        if feedback.size(1) == 57:
            track = feedback[:, 50:] * (f[:, 25:26] + f[:, 26:27])
        # The retargeting Jacobian maps elbow flexion to negative elbow pitch
        # and shoulder abduction to opposite roll signs on the two arms.
        upper = f[:, :2] + 0.045 * f[:, 12:14]
        fold = f[:, 4:6] + 0.09 * f[:, 16:18]
        opening = f[:, 2:4] + 0.08 * f[:, 14:16]
        posture = torch.zeros_like(base)
        posture[:, 13:19:5] = -track[:, 0:1] * upper / 0.368
        posture[:, 16:22:5] = -track[:, 1:2] * fold / 0.352
        posture[:, 14] = track[:, 2] * opening[:, 0] / 0.368
        posture[:, 19] = -track[:, 2] * opening[:, 1] / 0.368
        posture[:, 12] = track[:, 3] * (f[:, 11] + track[:, 4] * f[:, 23]) / 0.433
        swing = 1.0 - stance
        knee_track = track[:, 5:6] * (f[:, 8:10] + 0.10 * f[:, 20:22]) * swing
        hip_track = -track[:, 6:7] * (f[:, 6:8] + 0.10 * f[:, 18:20]) * swing
        posture[:, 3:12:6] = knee_track / 0.428
        posture[:, 0:12:6] = (hip_track - 0.38 * knee_track) / 0.428
        base = base + posture.clamp(-2.5, 2.5)
        # The small phase-independent arm offset sets the carrying angle.
        # Torso flexion and stance yaw compensate the change in arm momentum.
        carry = feedback[:, 50:] if feedback.size(1) == 56 else self.carriage.expand(len(f), -1)
        static = torch.zeros_like(base)
        static[:, 16:22:5] = -carry[:, 0:1] / 0.352
        static[:, 14] = carry[:, 1] / 0.368
        static[:, 19] = -carry[:, 1] / 0.368
        static[:, 13:19:5] = carry[:, 2:3] / 0.368
        static[:, 12] = carry[:, 3] * (f[:, 11] + 0.16 * f[:, 23]) / 0.433
        lift = carry[:, 4:5] * (1.0 - stance)
        static[:, 3:12:6] = lift / 0.428
        static[:, 0:12:6] = -0.40 * lift / 0.428
        static[:, 2:12:6] = -carry[:, 5:6] * stance * yaw
        return base + gate * static


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('actor', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--calibration-from', type=Path)
    a = p.parse_args()
    extra = {
        name: b''
        for name in (
            'motions.npz',
            'training.json',
            'feedback.json',
            'population.json',
            'ppo.json',
            'calibration.json',
        )
    }
    base = torch.jit.load(str(a.actor), map_location='cpu', _extra_files=extra)
    model = ContactBalance(base).eval()
    if a.calibration_from:
        aux = {'population.json': b''}
        trained = torch.jit.load(str(a.calibration_from), map_location='cpu', _extra_files=aux)
        model.calibration.copy_(trained.calibration)
        for name in ('run_tracking', 'kick_tracking', 'carriage'):
            if hasattr(trained, name):
                getattr(model, name).copy_(getattr(trained, name))
        extra.update(aux)
    torch.jit.save(torch.jit.script(model), str(a.output), _extra_files=extra)
