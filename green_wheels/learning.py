"""Tensor-only wheel learning semantics, independent of simulator startup."""
import torch


def feasible_leader_limits(source, leaders):
    """Intersect leader URDF limits with its physical mimic followers' limits."""
    joints = {j.get('name'): j for j in source.findall('joint') if j.get('type') != 'fixed'}
    limits = {name: (float(j.find('limit').get('lower')), float(j.find('limit').get('upper')))
              for name, j in joints.items()}
    for name, joint in joints.items():
        mimic = joint.find('mimic')
        if mimic is None:
            continue
        a, b = float(mimic.get('multiplier', 1)), float(mimic.get('offset', 0))
        lo, hi = sorted(((limits[name][0]-b)/a, (limits[name][1]-b)/a))
        leader = mimic.get('joint')
        lower, upper = limits[leader]
        limits[leader] = max(lower, lo), min(upper, hi)
    if any(lo > hi for lo, hi in limits.values()):
        raise ValueError('Incompatible physical mimic limits')
    return {name: limits[name] for name in leaders}


def periodic_positions(q, wheel_ids):
    ordinary = [i for i in range(q.shape[-1]) if i not in wheel_ids]
    wheels = q[:, wheel_ids]
    return torch.cat((q[:, ordinary], wheels.sin(), wheels.cos()), -1)


def command_ranges(stage):
    stages = {'stand': ((0., 0.), (0., 0.)),
              'translate': ((-.5, .5), (0., 0.)),
              'turn': ((-.5, .5), (-.5, .5))}
    if stage not in stages:
        raise ValueError('Explicit curriculum stage required')
    return stages[stage]


def reward_terms(vx, yaw, command, gravity_z, height, loaded):
    fallen = (height < .98) | (gravity_z > -.6)
    supported = (~fallen & loaded).float()
    return {'survive': torch.where(fallen, -torch.ones_like(vx)*50., torch.ones_like(vx)),
            'upright': torch.exp(-10.*(gravity_z + 1.).abs()) * supported,
            'track': torch.exp(-((vx-command[:, 0])/.3)**2) * supported,
            'yaw': torch.exp(-((yaw-command[:, 1])/.4)**2) * supported}


def balance_objective(gravity_y, lateral_velocity, roll_rate, leg_position_residual, supported):
    """Dimensionless recovery costs; multiplies the existing 0..2/s upright bonus.

    No negative living return is introduced: losing this bonus cannot make an
    earlier death cheaper through accumulated shaping penalties. Native fall and
    failure penalties/gates remain separate. Inputs use rad, m/s and rad/s.
    """
    costs = dict(roll_tilt=(gravity_y/.15).square(),
                 lateral_velocity=(lateral_velocity/.25).square(),
                 roll_rate=(roll_rate/.75).square(),
                 posture=.1*(leg_position_residual/.3).square().mean(-1))
    score = torch.exp(-sum(costs.values())) * supported.float()
    return score, costs


def contact_mapping(body_positions, sensor_positions):
    """Resolve native sensor order without relaxing the position/uniqueness check."""
    # cdist's matrix-multiply path (>25 points) cancels small separations
    # at large world coordinates. Direct differences preserve the fixed tolerance.
    distance = (body_positions[:, None] - sensor_positions[None, :]).norm(dim=-1)
    mapping = distance.argmin(-1)
    assert len(set(mapping.cpu().tolist())) == body_positions.shape[0]
    assert float(distance.min(-1).values.max()) < 1e-4
    return mapping
