"""Audit slow walking from physical contact and body motion in green_city_77_."""

from math import acos, exp

import numpy as np

from green_locomotion.forward_evidence import GaitEpisode
from green_locomotion.phase_gait import human_step_period


def ankle_lead(feet_xy, heading):
    """Positive when the left ankle leads along the local forward direction."""
    heading = np.asarray(heading)
    direction = np.stack((np.cos(heading), np.sin(heading)), axis=-1)
    return ((feet_xy[..., 0, :] - feet_xy[..., 1, :]) * direction).sum(axis=-1)


class ArmSwing:
    """Supply reciprocal shoulder references from the currently measured stride."""

    def __init__(self, count, dt):
        self.offset = np.zeros(count, dtype=np.float32)
        self.velocity = np.zeros(count, dtype=np.float32)
        self.previous_lead = None
        self.restarting = np.zeros(count, dtype=bool)
        self.dt = dt
        self.velocity_response = 1. - exp(-dt / .045)
        self.response = 1. - exp(-dt / .065)

    def reset(self, ids):
        self.offset[ids] = self.velocity[ids] = 0.
        self.restarting[ids] = True

    def advance(self, feet_xy, yaw, forward):
        # Both shoulder pitch axes point left. Positive pitch moves the arm back,
        # so the leading ankle drives its own arm back and the other arm forward.
        lead = ankle_lead(feet_xy, yaw)
        if self.previous_lead is not None:
            velocity = (lead - self.previous_lead) / self.dt
            velocity[self.restarting] = 0.
            self.velocity += self.velocity_response * (velocity - self.velocity)
        self.previous_lead = lead
        self.restarting.fill(False)
        walk = np.clip((forward - .18) / .27, 0., 1.)
        # Anticipate the stride slightly to compensate for the shoulder drive response.
        target = np.clip(1.15 * lead + .13 * self.velocity, -.23, .23) * walk
        self.offset += self.response * (target - self.offset)
        return np.stack((self.offset, -self.offset), axis=1)


def grounded_stride(contact, com_z, normal_force, dt):
    """Measure spring-like compression and the vertical load peak in mid-stance."""
    single = contact.sum(axis=1) == 1
    edges = np.flatnonzero(np.diff(single, prepend=False, append=False))
    drops, peaks = [], []
    for a, b in zip(edges[::2], edges[1::2]):
        if a == 0 or b == len(single) or (b - a) * dt < .14:
            continue
        # Both margins must be real double support, with one planted foot through the middle.
        if not (contact[a - 1].all() and contact[b].all()) or not (contact[a:b] == contact[a]).all():
            continue
        length = b - a
        early = slice(a, a + max(1, round(.23 * length)))
        mid = slice(a + round(.37 * length), a + round(.63 * length))
        late = slice(a + round(.77 * length), b)
        drops.append(min(com_z[early].mean(), com_z[late].mean()) - com_z[mid].mean())
        flanks = max(normal_force[early].mean(), normal_force[late].mean())
        peaks.append(normal_force[mid].mean() / max(flanks, 1.) - 1.)
    passes = sum(bool(drop >= .006 and peak >= .07) for drop, peak in zip(drops, peaks))
    return passes, round(float(np.median(drops)), 3) if drops else None


def summarize_walk(dt, command, speed, contact, feet_xyz, progress, base_height, gravity_z,
                   shoulder_pitch, lead, *, running=False, flight_samples=None, dynamics=None):
    """Measure the longest steady walking interval in a single assignment."""
    finite = (np.isfinite(command) & np.isfinite(speed) & np.isfinite(progress)
              & np.isfinite(base_height) & np.isfinite(gravity_z) & np.isfinite(feet_xyz).all(axis=(1, 2))
              & np.isfinite(shoulder_pitch).all(axis=1) & np.isfinite(lead))
    moving = finite & (command >= (1.20 if running else .34)) & (speed >= (.95 if running else .20))
    boundaries = np.flatnonzero(np.diff(moving, prepend=False, append=False))
    intervals = list(zip(boundaries[::2], boundaries[1::2]))
    start, end = max(intervals, key=lambda span: span[1] - span[0], default=(0, 0))
    # Trim the entry and exit transitions from a sustained stretch of walking.
    trim = round(.35 / dt)
    start, end = start + trim, end - trim
    if (end - start) * dt < (1.15 if running else 2.):
        return {'measured': False}

    stance_z = feet_xyz[start:end, :, 2]
    support = contact[start:end]
    if not support.any(axis=0).all():
        return {'measured': False}
    reference = [float(np.min(stance_z[support[:, foot], foot])) for foot in range(2)]
    gait = GaitEpisode(float(progress[start]), reference)
    for sample in range(start, end):
        height, tilt = float(base_height[sample]), acos(float(np.clip(-gravity_z[sample], -1., 1.)))
        gait.sample((sample + 1) * dt, float(progress[sample]), height, tilt,
                    contact[sample], feet_xyz[sample, :, 2], False, True)

    count = sum(gait.steps)
    swing = [event['landing_s'] - event['lift_s'] for event in gait.step_events]
    clearance = [event['clearance_m'] for event in gait.step_events]
    lifts = [[event['clearance_m'] for event in gait.step_events if event['foot'] == side]
             for side in range(2)]
    old, new = feet_xyz[start:end-1, :, :2], feet_xyz[start+1:end, :, :2]
    planted = support[:-1] & support[1:]
    ankle_speed = np.linalg.norm(new - old, axis=-1) / dt
    slip = ankle_speed[planted]
    foot_slip = [round(float(np.median(ankle_speed[mask, i])), 3) if mask.any() else None
                 for i, mask in enumerate(planted.T)]
    elapsed_s = (end - start) * dt
    shoulders = shoulder_pitch[start:end]
    shoulder_difference = shoulders[:, 0] - shoulders[:, 1]
    stride_lead = lead[start:end]
    reciprocal = (float(np.corrcoef(shoulder_difference, stride_lead)[0, 1])
                  if min(shoulder_difference.std(), stride_lead.std()) > 1e-6 else None)
    arm_phase = [round(float(np.corrcoef(pitch, direction * stride_lead)[0, 1]), 3)
                 if min(pitch.std(), stride_lead.std()) > 1e-6 else None
                 for pitch, direction in zip(shoulders.T, (1., -1.))]
    # Contact history covers every physics substep. A jog can have only one
    # airborne control frame, so count continuous gaps at the physics rate.
    subsamples = (~support.any(axis=1))[:, None] if flight_samples is None else flight_samples[start:end]
    samples_per_control = subsamples.shape[1]
    flight = subsamples.reshape(-1)
    edges = np.flatnonzero(np.diff(flight, prepend=False, append=False))
    raised = ((stance_z - reference) >= .008).all(axis=1)
    durations = [(b - a) * dt / samples_per_control for a, b in zip(edges[::2], edges[1::2])
                 if 0 < a < b < len(flight) and raised[a//samples_per_control:(b-1)//samples_per_control + 1].any()]
    complete_flights = sum(bool(duration >= .024 - 1e-9) for duration in durations)
    mean_speed = float(speed[start:end].mean())
    cadence = 60 * count / elapsed_s
    human_cadence = None if running else float(60 / human_step_period(mean_speed))
    alternating = count >= 4 and min(gait.steps) >= 1 and gait.alternations >= .8 * (count - 1)
    double_support = float(support.all(axis=1).mean())
    compression_steps, compression_m = 0, None
    if running and dynamics is not None and np.isfinite(dynamics[start:end]).all():
        com_z, normal_force = dynamics[start:end].T
        compression_steps, compression_m = grounded_stride(support, com_z, normal_force, dt)
    gait_kind = None
    if running and alternating and mean_speed >= 1.30 and complete_flights >= 2:
        gait_kind = 'aerial_run'
    elif (running and alternating and mean_speed >= 1.45 and double_support <= .25
          and not complete_flights and compression_steps >= 3):
        gait_kind = 'grounded_run'
    swing_range = np.percentile(shoulders, 95., axis=0) - np.percentile(shoulders, 5., axis=0)
    return {
        'measured': True,
        'window_s': [round((start + 1) * dt, 3), round(end * dt, 3)],
        'mean_speed_m_s': round(mean_speed, 3),
        'flight_phases': complete_flights,
        'longest_flight_s': round(max(durations, default=0.), 3),
        'running_verified': gait_kind is not None,
        'running_style': gait_kind,
        'spring_like_stances': compression_steps,
        'median_midstance_com_drop_m': compression_m,
        'landings_left_right': gait.steps,
        'alternation_fraction': round(gait.alternations / (count - 1), 3) if count > 1 else None,
        'cadence_steps_per_min': round(cadence, 1),
        'human_reference_steps_per_min': round(human_cadence, 1) if human_cadence else None,
        'distance_per_step_m': round(mean_speed * elapsed_s / count, 3) if count else None,
        'double_support_fraction': round(double_support, 3),
        'no_support_fraction': round(float(flight.mean()), 3),
        'median_swing_s': round(float(np.median(swing)), 3) if swing else None,
        'median_ankle_lift_m': round(float(np.median(clearance)), 3) if clearance else None,
        'median_ankle_lift_m_left_right': [round(float(np.median(v)), 3) if v else None for v in lifts],
        'shoulder_pitch_range_rad_left_right': np.round(swing_range, 3).tolist(),
        'reciprocal_arm_swing_correlation': round(reciprocal, 3) if reciprocal is not None else None,
        'median_supported_ankle_speed_m_s': round(float(np.median(slip)), 3) if len(slip) else None,
        'arm_stride_correlation_left_right': arm_phase,
        'supported_ankle_speed_m_s_left_right': foot_slip,
    }


def verified_walk(report):
    """Production criteria for reciprocal walking, evaluated independently per Green."""
    if not report.get('measured'):
        return False
    slip = report.get('supported_ankle_speed_m_s_left_right', ())
    phase = report.get('arm_stride_correlation_left_right', ())
    lifts = report.get('median_ankle_lift_m_left_right', ())
    if len(slip) != 2 or len(phase) != 2 or len(lifts) != 2:
        return False
    cadence = report['cadence_steps_per_min']
    reference = report['human_reference_steps_per_min']
    return (min(report['landings_left_right']) >= 2
            and (report['alternation_fraction'] or 0.) >= .80
            and .70 * reference <= cadence <= 1.40 * reference
            and report['no_support_fraction'] <= .05
            and all(v is not None and v >= .025 for v in lifts)
            and all(v is not None and v <= .08 for v in slip)
            and all(v is not None and v >= .65 for v in phase)
            and min(report['shoulder_pitch_range_rad_left_right']) >= .15)


class FleetGait:
    """Collect native quantities in fleet order without affecting policy inputs."""

    def __init__(self, assignments, steps, dt, substeps=1):
        self.assignments, self.dt = assignments, dt
        shape = (steps, len(assignments))
        self.command = np.empty(shape)
        self.speed = np.empty(shape)
        self.pose = np.empty((*shape, 4))
        self.contact = np.empty((*shape, 2), dtype=bool)
        self.feet_xyz = np.empty((*shape, 2, 3))
        self.shoulders = np.empty((*shape, 2))
        self.flight = np.empty((*shape, substeps), dtype=bool)
        self.dynamics = np.full((*shape, 2), np.nan)

    def record(self, step, command, speed, pose, gravity_z, contact, feet_xyz, shoulders, flight, dynamics=None):
        self.command[step] = command
        self.speed[step] = speed
        self.pose[step, :, :3] = pose[:, :3]
        self.pose[step, :, 3] = gravity_z
        self.contact[step] = contact
        self.feet_xyz[step] = feet_xyz
        self.shoulders[step] = shoulders
        self.flight[step] = flight
        if dynamics is not None:
            self.dynamics[step] = dynamics

    def reports(self, *, walk_until=None):
        rows = []
        for i, assignment in enumerate(self.assignments):
            pose = self.pose[:, i]
            progress = [assignment.route.coordinates(xy)[0] for xy in pose[:, :2]]
            command = self.command[:, i]
            if walk_until is not None:
                command = command.copy()
                command[walk_until:] = 0.
            rows.append(summarize_walk(self.dt, command, self.speed[:, i],
                                       self.contact[:, i], self.feet_xyz[:, i], progress,
                                       pose[:, 2], pose[:, 3], self.shoulders[:, i],
                                       ankle_lead(self.feet_xyz[:, i, :, :2], assignment.route.heading),
                                       running=assignment.running and walk_until is None,
                                       flight_samples=self.flight[:, i], dynamics=self.dynamics[:, i]))
        return rows
