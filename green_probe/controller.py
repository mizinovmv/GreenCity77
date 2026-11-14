"""Fresh diagnostic joint schedule; a frozen linear MLP has no simulator handles."""
import torch
from green_task.scope import SealedMLPPort


def make_controller(names, lower, upper, initial, mode="full"):
    targets = initial.repeat(3, 1)
    for i, name in enumerate(names):
        if mode == 'full' and name.startswith('left_'):
            if 'shoulder_pitch' in name:
                targets[1, i], targets[2, i] = -.4, -.6
            if 'wrist_pitch' in name:
                targets[1, i], targets[2, i] = .25, .4
            if 'shoulder_roll' in name:
                targets[2, i] = .2
            if any(f in name for f in ('index', 'middle', 'ring', 'pinky')):
                targets[1:, i] = .05
        if mode == 'full':
            for joint, value in [('hip_pitch',-.4), ('knee_pitch',.8), ('ankle_pitch',-.4)]:
                if joint in name:
                    targets[2, i] = value
        if mode == 'arm' and 'shoulder_pitch' in name:
            targets[1, i], targets[2, i] = -.55, -1.1
        if mode == 'finger' and name == 'left_index_proximal_joint':
            targets[1, i] = .05
    targets = targets.maximum(lower).minimum(upper)
    layer = torch.nn.Linear(5, len(names), bias=False, device=initial.device)
    with torch.no_grad():
        layer.weight.zero_()
        layer.weight[:, :3].copy_(targets.T)
        for i, name in enumerate(names):
            if 'ankle_pitch' in name:
                layer.weight[i, 3], layer.weight[i, 4] = .8, .15
    layer.requires_grad_(False)
    return SealedMLPPort(layer, lower, upper)


def configure_drives(embodiment, finger_speed=1., finger_damping=.2, passive_finger_leaders=False):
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
            values = 20., 2., 40., 3.
        elif 'wrist' in name:
            values = 2., 2., 20., 1.
        else:
            values = .2, 1., 2., .2
        if any(f in name for f in ('thumb','index','middle','ring','pinky')):
            values = (values[0], finger_speed, values[2], finger_damping)
        drive.effort_limit_sim, drive.velocity_limit_sim = values[:2]
        if drive.stiffness != 0.:
            drive.stiffness, drive.damping = values[2:]
            if passive_finger_leaders and any(f in name for f in ('thumb','index','middle','ring','pinky')):
                drive.effort_limit_sim, drive.stiffness, drive.damping = 0., 0., 0.
    for joint in embodiment.source.findall('joint'):
        mimic = joint.find('mimic')
        if mimic is not None:
            drives[joint.get('name')].velocity_limit_sim = drives[mimic.get('joint')].velocity_limit_sim * abs(float(mimic.get('multiplier', 1)))
    for name, drive in drives.items():
        parameters[name] = [drive.effort_limit_sim, drive.velocity_limit_sim, drive.stiffness, drive.damping]
    return parameters


def contact_stops(rows):
    """Withdraw from any reported hand/tool contact, including an unplanned tool."""
    return [any(flag is True for flag in row['hand_tool_contact'].values()) for row in rows]
