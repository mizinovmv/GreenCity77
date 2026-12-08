"""Batched step timing references for Green's native whole-body actor."""

import numpy as np


WALK_COMMAND = (.55, .95)
RUN_SPEED = 1.80
RUN_PERIOD_S = .73
SPRING_RUN_SPEED = 2.42
AIRBORNE_STANCE = .38
AIRBORNE_APEX_PHASE = .21
AIRBORNE_HEIGHT_M = .042
HIP_KNEE = ('hip_pitch_joint', 'knee_crank_joint')


def human_step_period(speed):
    """Slow human gait fit in SI units (Wu et al., 2019, Table 1)."""
    return .378 * np.maximum(np.asarray(speed) / 2.98, .08) ** -.423


class PhaseGait:
    """Command joint references and an alternating contact schedule per robot."""

    def __init__(self, controller, dt, *, propulsion=False, walk_rhythm=False, airborne=False, spring_run=False,
                 contact_stride=None, touchdown_response_s=0., walk_dorsiflexion_rad=None, spring_compression_rad=.30):
        self.dt = dt
        self.contact_stride = contact_stride
        self.propulsion = propulsion
        self.walk_rhythm = walk_rhythm
        self.airborne = airborne
        self.spring_run = spring_run
        self.spring_compression = spring_compression_rad
        self.touchdown_response = -np.expm1(-dt / touchdown_response_s) if touchdown_response_s > 0. else 0.
        self.walk_dorsiflexion = None
        if walk_dorsiflexion_rad is not None:
            self.walk_dorsiflexion = np.asarray(walk_dorsiflexion_rad, dtype=float)
            if (self.walk_dorsiflexion.shape != (controller.num_envs,)
                    or not np.isfinite(self.walk_dorsiflexion).all() or np.any(self.walk_dorsiflexion < 0.)):
                raise ValueError('Expected one nonnegative swing dorsiflexion angle per Green')
        self.root_height = controller.commands[:, controller.command_names.index('root_height')].copy() if propulsion else None
        self.phase = np.zeros(controller.num_envs)
        self.blend = np.zeros_like(self.phase)
        if spring_run:
            self.previous_contact = np.zeros((controller.num_envs, 2), dtype=bool)
            self.pending_phase = np.zeros(controller.num_envs)
        self.names = tuple(f'{side}_{joint}' for side in ('left', 'right') for joint in HIP_KNEE)
        indices = [controller.command_names.index(name) for name in self.names]
        self.neutral = controller.commands[:, indices].copy()
        if propulsion:
            self.ankles = tuple(f'{side}_ankle_{side_pin}_crank_joint' for side in ('left', 'right')
                                for side_pin in ('u', 'b'))
            self.ankle_neutral = controller.commands[:, [controller.command_names.index(n) for n in self.ankles]].copy()

    def reset(self, ids):
        self.phase[ids] = 0.
        self.blend[ids] = 0.
        if self.spring_run:
            self.previous_contact[ids] = False
            self.pending_phase[ids] = 0.

    def _synchronize_touchdown(self, contact_time, run, period):
        contact = contact_time > 0.
        touchdown = contact & ~self.previous_contact
        self.previous_contact[:] = contact
        expected_phase = (contact_time + self.dt) / period[:, None]
        phase_error = (expected_phase - self.phase[:, None] - [0., .5] + .5) % 1. - .5
        correction = np.clip(np.where(touchdown, phase_error, 0.).sum(axis=1), -.065, .065)
        stable_stride = (run > .85) & (self.blend > .9) & (touchdown.sum(axis=1) == 1)
        if self.contact_stride is not None:
            correction = self.contact_stride.touchdown(correction, stable_stride, touchdown, self.blend)
        else:
            correction = correction * stable_stride
        if self.touchdown_response:
            # A landing can request more than one tick of phase travel. Spread
            # that adjustment so neither hip nor knee reference jumps backward.
            steady = (run > .85) & (self.blend > .85)
            self.pending_phase = np.where(steady, self.pending_phase + correction, 0.)
            limit = .50 * self.dt / period
            applied = np.clip(self.touchdown_response * self.pending_phase, -limit, limit)
            self.pending_phase -= applied
            correction = np.where(steady, applied, correction)
        self.phase = (self.phase + correction) % 1.

    def advance(self, forward, running, *, contact_time=None, turn=0.):
        moving = forward >= .24
        self.blend += np.clip(moving - self.blend, -self.dt / .24, self.dt / .35)
        run = np.clip((forward - .90) / .62, 0., 1.) * running
        # Walking cadence follows the slow human speed-to-step-period fit.
        # The jogging period and swing clearance are controller tuning assumptions.
        step_s = human_step_period(forward)
        run_period = .66 if self.spring_run else RUN_PERIOD_S
        period = 2. * step_s * (1. - run) + run_period * run
        if self.contact_stride is not None:
            self.contact_stride.prepare(forward, running, turn)
            period = self.contact_stride.period(period)
        self.phase = (self.phase + self.dt / period * moving) % 1.
        if self.spring_run and contact_time is not None:
            self._synchronize_touchdown(contact_time, run, period)
        phase = (self.phase[:, None] + [0., .5]) % 1.
        run_stance = AIRBORNE_STANCE if self.airborne or self.spring_run else .42
        duty = (.64 * (1. - run) + run_stance * run)[:, None]
        if self.contact_stride is not None:
            duty = self.contact_stride.duty(duty)
        swing = phase >= duty
        # Ease the knee upward through swing and smoothly straighten for landing.
        u = np.clip((phase - duty) / (1. - duty), 0., 1.)
        swing_envelope = np.sin(np.pi * u) ** 2
        lift = swing_envelope
        drive = np.where(swing, .5 * np.cos(np.pi * u), -.5 * np.cos(np.pi * phase / duty))
        if self.contact_stride is not None:
            drive, lift = self.contact_stride.shape(drive, lift, phase, duty, swing, u)
        strength = self.blend[:, None]
        hip = strength * ((.38 + .27 * run[:, None]) * drive - .15 * lift)
        knee = strength * (.27 + .34 * run[:, None]) * lift
        if self.walk_rhythm:
            walk_strength = strength * (~running)[:, None]
            hip += .27 * walk_strength * drive
            knee += .13 * walk_strength * lift
        if self.contact_stride is not None:
            hip, knee = self.contact_stride.leg_range(hip, knee, strength, swing, phase, duty, lift, run)
        if self.propulsion:
            stance_progress = np.minimum(phase / duty, 1.)
            onset, span = (.10, .70) if self.spring_run else (0., .64)
            compress = np.sin(np.pi * np.clip((stance_progress - onset) / span, 0., 1.)) ** 2
            toe_off = np.sin(np.pi * np.clip((stance_progress - .50) / .52, 0., 1.)) ** 2
            if self.contact_stride is not None:
                toe_off = self.contact_stride.push_off(toe_off)
            run_strength = strength * run[:, None]
            if self.spring_run:
                compression, extension, plantarflexion = self.spring_compression, .185, .42
            else:
                compression, extension, plantarflexion = .16, .085, .26
            knee += run_strength * (compression * compress - extension * toe_off)
            crank_pitch = .957 * run_strength * (plantarflexion * toe_off - .12 * lift)
            if self.walk_dorsiflexion is not None:
                crank_pitch -= .957 * self.walk_dorsiflexion[:, None] * strength * swing_envelope
            cranks = np.repeat(crank_pitch, 2, axis=1)
        offsets = np.stack((hip, knee), axis=-1).reshape(-1, 4)
        refs = dict(zip(self.names, (self.neutral + offsets).T))
        if self.walk_rhythm:
            refs['roll'] = -.065 * self.blend * (~running) * np.sin(2. * np.pi * (self.phase - .065))
        if self.propulsion:
            refs.update(zip(self.ankles, (self.ankle_neutral + cranks).T))
            if self.spring_run:
                amplitude, phase_offset = .06, AIRBORNE_APEX_PHASE
            else:
                amplitude, phase_offset = (AIRBORNE_HEIGHT_M, AIRBORNE_APEX_PHASE) if self.airborne else (.033, .16)
            refs['root_height'] = self.root_height - amplitude * self.blend * run * np.cos(4. * np.pi * (self.phase - phase_offset))
        return refs, ~swing, self.blend.copy(), run
