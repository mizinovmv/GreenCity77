"""New joint-only stepping hypothesis; never a proven gait or a root controller."""
import math


def reference(time, stride=.08, slow_transfer=False):
    # Smooth 2s onset after .5s standing; 2s cycle with opposite swing halves.
    ramp = min(1., max(0., (time - .5) / 2.))
    ramp = ramp * ramp * (3. - 2. * ramp)
    wave = math.sin(math.pi * time / (2. if slow_transfer else 1.))
    sway = .24 if slow_transfer else .16
    result = {}
    for side, sign in [('left', 1.), ('right', -1.)]:
        swing = max(0., sign * wave) ** 2
        knee = ramp * (.25 + .55 * swing)
        # Squat compensation apportioned by source leg lengths .313/.425m.
        pitch = -.575 * knee - ramp * stride * sign * wave
        result.update({f'{side}_hip_pitch_joint': pitch,
                       f'{side}_knee_pitch_joint': knee,
                       f'{side}_ankle_pitch_joint': -pitch - knee,
                       f'{side}_hip_roll_joint': ramp * sway * wave,
                       f'{side}_ankle_roll_joint': -ramp * sway * wave,
                       f'{side}_hip_yaw_joint': 0.})
    return result


def attach(env, stride=.08, slow_transfer=False):
    """Add bounded targets through native PD actions; no pose/velocity/force writes."""
    import torch
    term = env.action_manager.get_term('joints')
    names = term.cfg.joint_names
    robot = env.scene['robot']
    ids = [robot.joint_names.index(n) for n in names]
    defaults = robot.data.default_joint_pos.torch[:, ids].clone()
    limits = robot.data.joint_pos_limits.torch[:, ids]
    previous = defaults.clone()
    original = term.process_actions

    def process(actions):
        nonlocal previous
        original(actions)
        times = (env.episode_length_buf * env.step_dt).cpu().tolist()
        references = [reference(t, stride, slow_transfer) for t in times]
        offsets = torch.tensor([[r.get(n, 0.) for n in names] for r in references], device=env.device)
        # Reset controller state only for the environments being physically reset.
        previous[env.episode_length_buf == 0] = defaults[env.episode_length_buf == 0]
        desired = term.processed_actions + offsets
        delta = (desired - previous).clamp(-2. * env.step_dt, 2. * env.step_dt)
        previous = (previous + delta).clamp(limits[:, :, 0], limits[:, :, 1])
        term.processed_actions.copy_(previous)

    term.process_actions = process
    return env
