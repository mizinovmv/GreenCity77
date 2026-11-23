"""Reward terms shared by every Green skill."""
BUS_LIMIT_W, TORQUE_MARGIN = 2400., .8
# Single-support reward as in the Isaac Lab G1 velocity task. The current Green gait keeps each foot in the air
# only 27% of the time with 46% double support at 0.5 m/s, so steps are short and low.
SINGLE_STANCE_MAX_S, MOVING_COMMAND = .4, .1
# G1 uses an 8 cm swing target at 1.32 m; Green is 1.80 m tall and must clear 15 cm curbs.
SWING_HEIGHT_M = .10


def single_stance(xp, contact_time, air_time, command_xy):
    """Time of the current single-support phase, capped, and zero without a walking command."""
    in_contact = contact_time > 0.
    in_mode = xp.where(in_contact, contact_time, air_time)
    single = in_contact.sum(dim=-1) == 1
    phase = xp.where(single.unsqueeze(-1), in_mode, xp.zeros_like(in_mode)).min(dim=-1)[0].clamp(max=SINGLE_STANCE_MAX_S)
    return phase * (command_xy.norm(dim=-1) > MOVING_COMMAND).to(phase.dtype)


SLOW_SWING_TARGET_S = .48


def slow_swing_timing(xp, contact_time, air_time, previous_air, forward_command):
    """Reward sustained single stance and give feedback at each physical landing."""
    in_contact = contact_time > 0.
    single = in_contact.sum(dim=-1) == 1
    duration = air_time.amax(dim=-1)
    ratio = duration / SLOW_SWING_TARGET_S
    hold = ratio.clamp(max=1.) - 3. * (ratio - 1.1).clamp(min=0., max=1.)
    landed = in_contact & (previous_air >= .08)
    error = (previous_air - SLOW_SWING_TARGET_S) / .13
    landing_score = (landed * (2. * xp.exp(-.5 * error ** 2) - 1.)).sum(dim=-1)
    return (1.2 * hold * single + 1.5 * landing_score) * (forward_command > .30)


def swing_deficit(xp, clearance, contact_time, command_xy, target=SWING_HEIGHT_M):
    """Squared shortfall of each swinging foot below the swing target, only while walking."""
    swinging = (contact_time <= 0.) & (command_xy.norm(dim=-1) > MOVING_COMMAND).unsqueeze(-1)
    shortfall = (target - clearance).clamp(min=0.) * swinging
    return (shortfall ** 2).sum(dim=-1)


def anchored_deviation(xp, action, original, weight):
    """Mean squared distance from the original network over the joints that weight keeps anchored."""
    return (weight * (action - original) ** 2).sum(dim=-1) / weight.sum(dim=-1).clamp(min=1.)


def reward_terms(xp, s):
    """Compute named batched reward terms from one state dictionary."""
    linear = xp.sum((s['command_xy'] - s['velocity_xy']) ** 2, dim=-1)
    tilt = xp.sum((s['gravity_xy'] - s['target_gravity_xy']) ** 2, dim=-1)
    excess = (xp.abs(s['torque_ratio']) - TORQUE_MARGIN).clamp(min=0.)
    power = (s['torque'] * s['joint_velocity']).clamp(min=0.).sum(-1)
    return {'track_linear': 2. * xp.exp(-4. * linear),
            'track_yaw': 1.5 * xp.exp(-4. * (s['command_yaw'] - s['yaw_rate']) ** 2),
            'track_height': xp.exp(-40. * (s['height'] - s['target_height']) ** 2),
            'track_tilt': xp.exp(-10. * tilt),
            'track_joints': xp.exp(-2. * xp.mean((s['upper_joints'] - s['upper_targets']) ** 2, dim=-1)),
            'alive': .25 + 0. * linear,
            'single_stance': 1. * single_stance(xp, s['contact_time'], s['air_time'], s['command_xy']),
            'swing_height': -20. * swing_deficit(xp, s['foot_clearance'], s['contact_time'], s['command_xy'],
                                                  s.get('swing_height_target', SWING_HEIGHT_M)),
            'vertical_speed': -.5 * s['velocity_z'] ** 2,
            'body_rock': -.05 * xp.sum(s['angular_xy'] ** 2, dim=-1),
            'action_rate': -.01 * xp.sum((s['action'] - s['previous_action']) ** 2, dim=-1),
            'torque': -.02 * xp.sum(s['torque_ratio'] ** 2, dim=-1),
            'torque_margin': -2. * xp.sum(excess ** 2, dim=-1),
            'bus_power': -xp.clamp(power / BUS_LIMIT_W - 1., min=0.) ** 2,
            'foot_slip': -.05 * s['foot_slip'],
            'stumble': -.5 * s['stumble'],
            'stay_near_original': -.2 * anchored_deviation(xp, s['action'], s['original_action'], s['anchor_weight'])}
