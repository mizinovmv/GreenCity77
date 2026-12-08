"""Run one batched motor actor for the entire Green fleet."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path


def body_frame_velocity(root):
    """Signed planar velocity in the recorded articulation frame."""
    import torch

    axes, scalar = -root[:, 3:6], root[:, 6:7]
    world = root[:, 7:10]
    cross = 2. * torch.cross(axes, world, dim=1)
    local = world + scalar * cross + torch.cross(axes, cross, dim=1)
    return local[:, :2]


def support_loads(sensor, feet):
    return (sensor.data.net_normal_forces_w_history.torch[:, 0, feet, 2] / 300.).clamp(0., 8.)


def attach_shared_motor(policy, env, assignments, checkpoint):
    import torch

    data = checkpoint.read_bytes()
    extras = {'motions.npz': b'', 'feedback.json': b''}
    actor = torch.jit.load(BytesIO(data), map_location=env.device, _extra_files=extras).eval()
    if not extras['motions.npz']:
        raise ValueError('Shared Green motor checkpoint has no embedded motion reference')
    feedback_settings = json.loads(extras['feedback.json'] or b'{}')
    policy.needs_kick_context = bool(feedback_settings.get('kick_ball_context'))
    measured_rates = bool(feedback_settings.get('motion_rate_feedback'))
    measured_speed = bool(feedback_settings.get('pelvis_speed_feedback'))
    body_velocity = bool(feedback_settings.get('body_velocity_feedback'))
    step_timing = bool(feedback_settings.get('step_timing_feedback'))
    if step_timing:
        from green_locomotion.step_clock import StepClock
        contacts = StepClock(len(assignments), env.device)
    if policy.needs_kick_context:
        policy.kick_context = torch.zeros((len(assignments), 3), dtype=torch.float32, device=env.device)
    robot = env.scene['robot']
    pelvis = robot.body_names.index('pelvis_link')
    center_shapes = bool(feedback_settings.get('center_motion_feedback'))
    support_forces = bool(feedback_settings.get('support_force_feedback'))
    if center_shapes:
        from green_locomotion.center_feedback import CenterFeedback, center_indices
        marker_centers = center_indices(robot.body_names)
        centered = CenterFeedback(robot.data.body_link_pos_w.torch[:, marker_centers])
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
    tracing = os.environ.get("GREEN_FIT_TRACE") == "1"
    if tracing:
        policy.demonstrations = []

    def infer(observations):
        obs = torch.as_tensor(observations, device=env.device)
        height = (robot.data.body_link_pos_w.torch[:, pelvis, 2:3] - 0.9).clamp(-0.5, 0.5)
        x = torch.cat((obs, height), dim=1)
        inputs = (x, command)
        if extras['feedback.json']:
            reference = torch.as_tensor(policy.motion_reference.motor_feedback, device=env.device)
            feedback = reference
            if feedback_settings.get('contact_feedback') or step_timing:
                touches = sensor.data.current_contact_time.torch[:, feet].clamp(0.0, 1.0)
            if feedback_settings.get('contact_feedback'):
                feedback = torch.cat((feedback, touches), 1)
            if feedback_settings.get('event_feedback'):
                event = torch.as_tensor(policy.motion_reference.event_feedback, device=env.device)
                feedback = torch.cat((feedback, event), 1)
            if feedback_settings.get('standing_feedback'):
                settled = torch.as_tensor(policy.motion_reference.standing_feedback, device=env.device)
                feedback = torch.cat((feedback, settled), 1)
            if feedback_settings.get('kick_contact_feedback'):
                impact = torch.as_tensor(policy.motion_reference.kick_contact_feedback, device=env.device)
                feedback = torch.cat((feedback, impact), 1)
            if policy.needs_kick_context:
                observed_ball = torch.as_tensor(policy.kick_context, device=env.device, dtype=x.dtype)
                feedback = torch.cat((feedback, observed_ball), 1)
            if measured_rates:
                rates = torch.as_tensor(policy.motion_reference.omega, device=env.device, dtype=x.dtype)
                feedback = torch.cat((feedback, rates), 1)
            if measured_speed or step_timing:
                speed = robot.data.root_lin_vel_w.torch[:, :2].norm(dim=1, keepdim=True)
            if measured_speed:
                feedback = torch.cat((feedback, speed), 1)
            if body_velocity:
                velocity = body_frame_velocity(env.scene['robot'].data.root_state_w.torch)
                feedback = torch.cat((feedback, velocity), 1)
            if step_timing:
                moving = (reference[:, 24:26].sum(1) > .5) & (speed[:, 0] >= .19)
                clock_state = contacts.update(touches, moving)
                feedback = torch.cat((feedback, clock_state), dim=1)
            if center_shapes:
                center_state = centered.observe(robot.data.body_link_pos_w.torch[:, marker_centers])
                feedback = torch.cat((feedback, center_state), dim=1)
            if support_forces:
                feedback = torch.cat((feedback, support_loads(sensor, feet)), dim=1)
            inputs = (x, command, feedback)
        if support_forces:
            # This checkpoint nests several actors. Keep TorchScript from
            # spending minutes inlining their graphs at the first decision.
            with torch.jit.optimized_execution(False):
                output = actor(*inputs)
        else:
            output = actor(*inputs)
        output = output.clamp(-10., 10.)
        if tracing:
            if policy.shared_motor_steps == 0:
                Path('snapshot-fields.json').write_text(json.dumps({
                    'joint_names': robot.joint_names,
                    'command_names': policy.controller.command_names,
                    'feature_size': sum(tensor.shape[1] for tensor in (*inputs, output)),
                    'physical_state': ('root_pose_velocity', 'joint_positions', 'joint_velocities', 'controller_commands'),
                }, indent=2) + '\n')
            state = torch.as_tensor(policy.controller.commands, device=env.device, dtype=x.dtype)
            row = torch.cat((*inputs, output, robot.data.root_state_w.torch, robot.data.joint_pos.torch,
                             robot.data.joint_vel.torch, state), dim=1)
            policy.demonstrations.append(row.cpu().numpy())
        policy.shared_motor_steps += 1
        return output.cpu().numpy()

    policy.controller.inference = infer

    def reset_shared(ids):
        rows = torch.as_tensor(ids, device=env.device)
        policy.motion_reference.reset(robot, ids)
        if step_timing:
            contacts.reset(rows)
        if center_shapes:
            centered.reset(robot.data.body_link_pos_w.torch[rows][:, marker_centers], rows)
        if policy.needs_kick_context:
            policy.kick_context[rows] = 0.

    policy.reset_shared = reset_shared
    digest = sha256(data).hexdigest()
    return extras['motions.npz'], dict(
        checkpoint=str(checkpoint), checkpoint_sha256=digest, shared_motor_sha256=digest
    )
