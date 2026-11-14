"""Replay recorded tensor observations through the exact sealed numerical port.

This is an offline control recurrence check, never a physics success witness.
"""
import json
from pathlib import Path
import sys
import torch
from green_probe.ik import SealedIKPort

root = Path(sys.argv[1])
parameters = json.loads((root/'output/parameters.json').read_text())
rows = json.loads((root/'output/steps.json').read_text())
names = parameters['joint_names']
bounds = torch.tensor(parameters['command_bounds'])
initial = torch.tensor(parameters['initial_joints'])
arm = [names.index('left_'+n+'_joint') for n in ('shoulder_pitch','shoulder_roll','shoulder_yaw','elbow_pitch','elbow_yaw','wrist_pitch','wrist_roll')]
balance = [names.index(s+'_ankle_pitch_joint') for s in ('left','right')]
port = SealedIKPort(bounds[:,0], bounds[:,1], initial, arm, balance)
maximum = 0.
n = len(names)
for current, following in zip(rows, rows[1:]):
    target = port.targets(torch.tensor(current['commanded_observation']))
    previous = torch.tensor(following['commanded_observation'])[:, n:2*n]
    error = float((target-previous).abs().max())
    maximum = max(maximum,error)
    torch.testing.assert_close(previous,target,rtol=0.,atol=2e-7)
print(json.dumps(dict(run=str(root),pairs=len(rows)-1,max_recurrence_error_rad=maximum,passed=True,physics_run=False)))
