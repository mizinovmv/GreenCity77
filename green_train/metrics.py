"""Per-skill training metrics and the thresholds Green needs for physical tasks in the city scene.

Accumulation runs on torch tensors inside the trainer. Thresholds, summaries and readiness checks use plain
Python, so the monitor can read metrics.json without the simulation runtime.
"""
SMOOTHING = .05
MOVING_COMMAND = .1
SATURATION_RATIO = .99
LIMIT_METRICS = ('saturated', 'peak_power')
FOOT_ORIGIN_HEIGHT_M = .067  # ankle_roll_link origin above flat ground in stance, trace issue5 r70: .066-.069 m
FIELDS = ('steps', 'lin_ratio', 'lin_count', 'yaw_ratio', 'yaw_count', 'height_error', 'tilt_error', 'joint_error',
          'saturated', 'peak_power', 'double_support', 'moving', 'clearance', 'swing', 'slip')

# Each check: metric, comparison, threshold, skills it applies to, source of the threshold.
LOCOMOTION = ('walk', 'arc', 'side_back', 'arms_walk', 'push', 'payload', 'steps')
CITY_TARGETS = (
    ('fall_rate', '<=', .02, None, 'Падения в городе недопустимы; 2% оставлены на толчки и шум обучения'),
    ('lin_ratio', '>=', .8, ('walk', 'arc', 'side_back', 'arms_walk'), 'Матрица: 80-120% команды'),
    ('lin_ratio', '<=', 1.2, ('walk', 'arc', 'side_back', 'arms_walk'), 'Матрица: 80-120% команды'),
    ('yaw_ratio', '>=', .8, ('turn', 'arc'), 'Матрица: разворот не менее 80%'),
    ('yaw_ratio', '<=', 1.2, ('turn', 'arc'), 'Матрица: разворот не более 120%'),
    ('height_error', '<=', .03, ('squat',), 'Присед для подъёма предметов: таз до 0,65 м'),
    ('tilt_error', '<=', .05, ('lean',), 'Наклон корпуса ±0,3 рад'),
    ('joint_error', '<=', .1, ('arms_stand', 'arms_walk', 'payload'), 'Руки в рабочих позах'),
    ('saturated', '<=', .01, None, '#94: момент у предела не более 1% времени'),
    ('peak_power', '<=', 2400., None, '#94 и real-v1: шина 48 В, 50 А'),
    ('double_support', '<=', .3, LOCOMOTION, 'G1 около 10%; исходный Green 46%'),
    ('clearance', '>=', .05, LOCOMOTION, 'Средняя высота переноса стопы, бордюры до 15 см'),
    ('step_height', '>=', .15, ('steps',), '#57 и #94: бордюр 15 см'),
)


def per_step(xp, s):
    """Return one row of FIELDS per environment for the current control step."""
    command, velocity = s['command_xy'], s['velocity_xy']
    command_norm = command.norm(dim=-1)
    moving = command_norm > MOVING_COMMAND
    lin = (command * velocity).sum(-1) / command_norm.clamp(min=1e-6) ** 2
    turning = s['command_yaw'].abs() > MOVING_COMMAND
    yaw = s['yaw_rate'] / s['command_yaw'].where(turning, xp.ones_like(s['command_yaw']))
    contact = s['contact_time'] > 0.
    swing = (~contact) & moving.unsqueeze(-1)
    clearance = (s['foot_clearance'] * swing).sum(-1)
    power = (s['torque'] * s['joint_velocity']).clamp(min=0.).sum(-1)
    one = xp.ones_like(command_norm)
    columns = {
        'steps': one,
        'lin_ratio': lin * moving, 'lin_count': moving.to(one.dtype),
        'yaw_ratio': yaw * turning, 'yaw_count': turning.to(one.dtype),
        'height_error': (s['height'] - s['target_height']).abs(),
        'tilt_error': (s['gravity_xy'] - s['target_gravity_xy']).norm(dim=-1),
        'joint_error': (s['upper_joints'] - s['upper_targets']).abs().mean(-1),
        'saturated': (s['torque_ratio'].abs() >= SATURATION_RATIO).any(-1).to(one.dtype),
        'peak_power': power,
        'double_support': (contact.all(-1) & moving).to(one.dtype), 'moving': moving.to(one.dtype),
        'clearance': clearance, 'swing': swing.sum(-1).to(one.dtype),
        'slip': s['foot_slip'],
    }
    return xp.stack([columns[name] for name in FIELDS], dim=-1)


def foot_clearance(xp, feet_position, ray_hits, radius=.12):
    """Foot sole height above the highest scanned ground within radius; an edge counts as an obstacle."""
    distance = (ray_hits[:, None, :, :2] - feet_position[:, :, None, :2]).norm(dim=-1)
    ground = ray_hits[..., 2].nan_to_num(-1e3, posinf=-1e3, neginf=-1e3)[:, None, :].expand_as(distance)
    near = ground.where(distance <= radius, xp.full_like(ground, -1e3)).amax(-1)
    nearest = ground.gather(-1, distance.argmin(-1, keepdim=True)).squeeze(-1)
    ground = near.where(near > -1e2, nearest)
    return (feet_position[..., 2] - ground - FOOT_ORIGIN_HEIGHT_M).clamp(min=0.)


class SkillMetrics:
    """Accumulate each episode, then fold finished episodes into a smoothed per-skill summary."""

    def __init__(self, skill_names, num_envs, device):
        import torch
        self.names = tuple(skill_names)
        self.sums = torch.zeros((num_envs, len(FIELDS)), device=device)
        self.peak = FIELDS.index('peak_power')
        self.summary = {name: {} for name in self.names}
        self.episodes = {name: 0 for name in self.names}

    def update(self, rows):
        peak = self.sums[:, self.peak].maximum(rows[:, self.peak])
        self.sums += rows
        self.sums[:, self.peak] = peak

    def finish(self, env_ids, skill_ids, fallen, step_heights=None):
        """Fold finished episodes. Arrays are aligned with env_ids; step_heights holds the stair height per episode."""
        if len(env_ids) == 0:
            return
        values = self.sums[env_ids].cpu().numpy()
        self.sums[env_ids] = 0.
        for index, (row, skill, fall) in enumerate(zip(values, skill_ids, fallen)):
            episode = episode_metrics(dict(zip(FIELDS, row.tolist())), bool(fall))
            if fall:
                # Impact spikes are not motor work; the fall itself is already counted in fall_rate.
                for name in LIMIT_METRICS:
                    episode.pop(name, None)
            name = self.names[skill]
            if step_heights is not None and name == 'steps' and not fall:
                episode['step_height'] = float(step_heights[index])
            self.episodes[name] += 1
            smooth(self.summary[name], episode, self.episodes[name])

    def log(self):
        """Flat scalar dictionary for the training logger."""
        return {f'City/{skill}/{metric}': value for skill, values in self.summary.items() for metric, value in values.items()}


def episode_metrics(sums, fallen):
    steps = max(sums['steps'], 1.)
    metrics = {'fall_rate': float(fallen), 'height_error': sums['height_error'] / steps,
               'tilt_error': sums['tilt_error'] / steps, 'joint_error': sums['joint_error'] / steps,
               'saturated': sums['saturated'] / steps, 'peak_power': sums['peak_power'], 'slip': sums['slip'] / steps}
    if sums['lin_count'] > 0:
        metrics['lin_ratio'] = sums['lin_ratio'] / sums['lin_count']
    if sums['yaw_count'] > 0:
        metrics['yaw_ratio'] = sums['yaw_ratio'] / sums['yaw_count']
    if sums['moving'] > 0:
        metrics['double_support'] = sums['double_support'] / sums['moving']
    if sums['swing'] > 0:
        metrics['clearance'] = sums['clearance'] / sums['swing']
    return metrics


def smooth(target, episode, count):
    """Exponential average; the first episodes use a plain mean so early values are not biased to zero."""
    rate = max(SMOOTHING, 1. / count)
    for name, value in episode.items():
        target[name] = value if name not in target else target[name] + rate * (value - target[name])


def readiness(summary, episodes=None, min_episodes=20):
    """Compare a per-skill summary with CITY_TARGETS; skills with too few episodes are reported as pending."""
    checks = []
    for metric, op, threshold, skills, source in CITY_TARGETS:
        for skill in (skills or tuple(summary)):
            values = summary.get(skill, {})
            count = (episodes or {}).get(skill, min_episodes)
            if metric not in values or count < min_episodes:
                status, value = 'pending', values.get(metric)
            else:
                value = values[metric]
                status = 'pass' if (value <= threshold if op == '<=' else value >= threshold) else 'fail'
            checks.append({'skill': skill, 'metric': metric, 'op': op, 'threshold': threshold,
                           'value': value, 'status': status, 'source': source})
    return checks
