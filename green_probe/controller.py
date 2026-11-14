"""Fresh diagnostic joint schedule; a frozen linear MLP has no simulator handles."""
import torch
from green_task.scope import SealedMLPPort


def make_controller(names, lower, upper, initial):
    targets = initial.repeat(3, 1)
    for i, name in enumerate(names):
        if 'shoulder_pitch' in name:
            targets[1, i], targets[2, i] = -.55, -1.1
        if any(f in name for f in ('index', 'middle', 'ring', 'pinky')):
            targets[1, i] = .5
    targets = targets.maximum(lower).minimum(upper)
    layer = torch.nn.Linear(3, len(names), bias=False, device=initial.device)
    with torch.no_grad():
        layer.weight.copy_(targets.T)
    layer.requires_grad_(False)
    return SealedMLPPort(layer, lower, upper)


def configure_drives(embodiment):
    """Simulation assumptions, not hardware ratings; preserve passive mimic gains."""
    drives = embodiment.scene_config.robot.actuators
    parameters = {}
    for name, drive in drives.items():
        if 'hip' in name or 'knee' in name:
            values = 120., 6., 1000., 60.
        elif 'ankle' in name:
            values = 60., 6., 1000., 50.
        elif 'waist' in name or 'torso' in name:
            values = 80., 4., 300., 20.
        elif 'shoulder' in name or 'elbow' in name:
            values = 35., 6., 80., 6.
        elif 'wrist' in name:
            values = 8., 6., 20., 1.
        else:
            values = 3., 4., 20., 1.
        drive.effort_limit_sim, drive.velocity_limit_sim = values[:2]
        if drive.stiffness != 0.:
            drive.stiffness, drive.damping = values[2:]
    for joint in embodiment.source.findall('joint'):
        mimic = joint.find('mimic')
        if mimic is not None:
            drives[joint.get('name')].velocity_limit_sim = drives[mimic.get('joint')].velocity_limit_sim * abs(float(mimic.get('multiplier', 1)))
    for name, drive in drives.items():
        parameters[name] = [drive.effort_limit_sim, drive.velocity_limit_sim, drive.stiffness, drive.damping]
    return parameters
