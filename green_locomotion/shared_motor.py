"""Run one batched motor actor for the entire Green fleet."""

from hashlib import sha256
from io import BytesIO
import json


def attach_shared_motor(policy, env, assignments, checkpoint):
    import torch

    data = checkpoint.read_bytes()
    extras = {'motions.npz': b'', 'feedback.json': b''}
    actor = torch.jit.load(BytesIO(data), map_location=env.device, _extra_files=extras).eval()
    feedback_settings = json.loads(extras['feedback.json'] or b'{}')
    robot = env.scene['robot']
    pelvis = robot.body_names.index('pelvis_link')
    # The high-level action request is available to every robot. No robot ID
    # or camera time is an input to the motor network.
    command = torch.tensor(
        [(a.route.duty == 'football', a.running) for a in assignments],
        device=env.device,
        dtype=torch.float32,
    )
    sensor = env.scene.sensors['contact_forces']
    feet, _ = sensor.find_bodies(['left_ankle_roll_link', 'right_ankle_roll_link'], preserve_order=True)
    policy.shared_motor_steps = 0

    def infer(observations):
        obs = torch.as_tensor(observations, device=env.device)
        height = (robot.data.body_link_pos_w.torch[:, pelvis, 2:3] - 0.9).clamp(-0.5, 0.5)
        x = torch.cat((obs, height), dim=1)
        if extras['feedback.json']:
            feedback = torch.as_tensor(policy.motion_reference.motor_feedback, device=env.device)
            if feedback_settings.get('contact_feedback'):
                touches = sensor.data.current_contact_time.torch[:, feet].clamp(0.0, 1.0)
                feedback = torch.cat((feedback, touches), 1)
            if feedback_settings.get('event_feedback'):
                event = torch.as_tensor(policy.motion_reference.event_feedback, device=env.device)
                feedback = torch.cat((feedback, event), 1)
            if feedback_settings.get('standing_feedback'):
                settled = torch.as_tensor(policy.motion_reference.standing_feedback, device=env.device)
                feedback = torch.cat((feedback, settled), 1)
            if hasattr(policy, 'population_parameters'):
                feedback = torch.cat((feedback, policy.population_parameters), 1)
            output = actor(x, command, feedback)
        else:
            output = actor(x, command)
        policy.shared_motor_steps += 1
        return output.clamp(-10.0, 10.0).cpu().numpy()

    policy.controller.inference = infer
    digest = sha256(data).hexdigest()
    return extras['motions.npz'], dict(
        checkpoint=str(checkpoint), checkpoint_sha256=digest, shared_motor_sha256=digest
    )
