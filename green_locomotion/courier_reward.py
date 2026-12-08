"""Force-aware motion rewards for the native Green courier."""

from math import ceil, expm1, isclose

from .courier_contacts import CourierContacts


def _landing_peak_cost(xp, force_n):
    """Give low loads room, then apply a quadratic knee with a linear tail."""
    excess = xp.clip((force_n - 4500.) / 2500., 0., None)
    knee = xp.clip(excess, 0., 1.)
    return .18 * (knee ** 2 + 2. * (excess - knee))


class CourierReward:
    """Track each environment's gait at the physics rate.

    Physics samples are oldest first, with positive normal force in newtons for
    the left and right feet. Base tracking uses body-frame velocities while
    pelvis velocity and foot velocities are world-frame. Speed targets are
    actual m/s, including the start and stop envelope. Residual commands are
    normalized to their joint limits.
    """

    def __init__(self, xp, count, *, physics_dt, control_dt, device=None, confirmed_impact=False):
        self.xp, self.count, self.dt, self.control_dt = xp, count, physics_dt, control_dt
        self.substeps = round(control_dt / physics_dt)
        if self.substeps < 1 or not isclose(self.substeps * physics_dt, control_dt):
            raise ValueError('Control period must contain whole physics steps')
        self.impact_ticks = ceil(.040 / physics_dt - 1e-9)
        self.swing_ticks = ceil(.066 / physics_dt - 1e-9)
        self.contact_ticks = ceil(.070 / physics_dt - 1e-9)
        self.flight_ticks = ceil(.024 / physics_dt - 1e-9)
        self.acceleration_response = -expm1(-control_dt / .045)
        self.contacts = CourierContacts(xp, count, physics_dt=physics_dt, device=device) if confirmed_impact else None
        options = {} if device is None else {'device': device}
        self.offsets = xp.arange(1, self.substeps + 1, dtype=xp.int64, **options)
        self.tick = xp.zeros(count, dtype=xp.int64, **options)
        self.last_loaded = xp.zeros((count, 2), dtype=xp.int64, **options)
        self.last_unloaded = xp.zeros_like(self.last_loaded)
        self.last_landing = xp.zeros_like(self.last_loaded)
        self.last_body_support = xp.zeros_like(self.tick)
        self.last_step = xp.zeros_like(self.tick)
        self.last_side = xp.zeros_like(self.tick)
        self.last_interval = xp.zeros(count, dtype=xp.float32, **options)
        self.previous_angular = xp.zeros((count, 2), dtype=xp.float32, **options)
        self.older_angular = xp.zeros_like(self.previous_angular)
        self.previous_sole_speed = xp.zeros_like(self.previous_angular)
        self.previous_pelvis_velocity = xp.zeros((count, 3), dtype=xp.float32, **options)
        self.pelvis_acceleration = xp.zeros_like(self.previous_pelvis_velocity)
        self.landing_impulse = xp.zeros_like(self.previous_angular)
        self.landing_peak = xp.zeros_like(self.landing_impulse)
        self.landing_at_pace = self.last_loaded != 0
        self.last_step_impulse = xp.zeros_like(self.last_interval)
        self.last_step_at_pace = self.last_step != 0
        self.previous_residual = None
        self._state = (
            self.tick, self.last_loaded, self.last_unloaded, self.last_landing, self.last_body_support,
            self.last_step, self.last_side, self.last_interval, self.previous_angular,
            self.older_angular, self.previous_sole_speed, self.previous_pelvis_velocity,
            self.pelvis_acceleration, self.landing_impulse, self.landing_peak, self.landing_at_pace,
            self.last_step_impulse, self.last_step_at_pace,
        )

    def reset(self, ids):
        """Clear selected episode histories without touching neighboring rows."""
        for value in self._state:
            value[ids] = 0
        if self.previous_residual is not None:
            self.previous_residual[ids] = 0
        if self.contacts is not None:
            self.contacts.reset(ids)

    def _last_event(self, hit, ticks, previous):
        xp = self.xp
        samples = xp.where(hit, ticks, previous[:, None, ...])
        # Torch returns both values and indices. NumPy provides the same prefix
        # maximum through the ufunc, which lets local tests run without Torch.
        if hasattr(xp, 'cummax'):
            return xp.cummax(samples, 1).values
        return xp.maximum.accumulate(samples, axis=1)

    def step(self, *, target_speed, velocity_xy, pelvis_velocity_w, gravity_xy, angular_xy, sole_velocity_xy,
             normal_force_history, residual, valid):
        """Return per-row reward terms and metrics. Invalid rows clear history."""
        xp = self.xp
        if normal_force_history.shape != (self.count, self.substeps, 2):
            raise ValueError('Expected one chronological normal-force sample per physics substep and foot')
        if self.previous_residual is None:
            self.previous_residual = xp.zeros_like(residual)

        ticks = self.tick[:, None, None] + self.offsets[None, :, None]
        loaded = normal_force_history > 25.
        last_loaded = self._last_event(loaded, ticks, self.last_loaded)
        prev_loaded = xp.concatenate((self.last_loaded[:, None], last_loaded[:, :-1]), 1)
        last_unloaded = self._last_event(~loaded, ticks, self.last_unloaded)
        support_age = ticks - last_unloaded
        landed = loaded & (support_age == 1) & (ticks - prev_loaded - 1 >= self.swing_ticks)
        last_landing = self._last_event(landed, ticks, self.last_landing)
        landing_age = ticks - last_landing
        early_force = xp.where((last_landing > 0) & (landing_age < self.impact_ticks), normal_force_history, 0.)
        foot_peak = xp.amax(early_force, 1)
        foot_impulse = xp.sum(early_force, 1) * self.dt
        impulse = xp.sum(foot_impulse, 1)
        physical_strike = xp.any(landed, 1)
        accumulated_impulse = xp.where(physical_strike, 0., self.landing_impulse) + foot_impulse
        previous_peak = xp.where(physical_strike, 0., self.landing_peak)
        landing_peak = xp.maximum(previous_peak, xp.asarray(foot_peak, dtype=self.landing_peak.dtype))
        # Pay the growth in per-foot cost as samples arrive. This sums to one
        # cost per strike regardless of the contact's position in the control step.
        peak_cost = xp.sum(_landing_peak_cost(xp, landing_peak) - _landing_peak_cost(xp, previous_peak), 1)

        running = target_speed >= 1.45
        pace = running & (velocity_xy[:, 0] >= .8 * target_speed)
        landing_at_pace = xp.where(physical_strike, pace[:, None], self.landing_at_pace)
        if self.contacts is None:
            confirmed = loaded & (support_age == self.contact_ticks) & (landing_age == self.contact_ticks - 1)
            touchdown_tick = xp.amax(xp.where(confirmed, last_landing, 0), 1)
            touched = touchdown_tick > 0
            confirmed_peaks = xp.where(touched, landing_peak, 0.)
            step_impulse = xp.sum(xp.where(touched, accumulated_impulse, 0.), 1)
            step_at_pace = pace & xp.any(touched & landing_at_pace, 1)
        else:
            touchdown_tick, confirmed_peaks, confirmed_impulse = self.contacts.step(normal_force_history, valid)
            touched = touchdown_tick > 0
            step_impulse = xp.sum(confirmed_impulse, 1)
            step_at_pace = pace & xp.any(touched, 1)
            # Keep a small immediate cost for sharp scuffs and score sustained
            # landings by the same definition as the city comparison.
            peak_cost = .15 * peak_cost + xp.sum(_landing_peak_cost(xp, confirmed_peaks), 1)
        touchdown_count = xp.sum(touched, 1)
        side = xp.where(touchdown_tick[:, 0] > 0, 1, -1)
        new_step = (touchdown_count == 1) & running
        step_tick = xp.amax(touchdown_tick, 1)
        interval = (step_tick - self.last_step) * self.dt
        recent = new_step & (self.last_step > 0) & (interval <= .85)
        alternating = recent & (side != self.last_side) & (interval >= .16) & (interval <= .72)
        gap = xp.where(alternating & (self.last_interval > 0.), xp.abs(interval - self.last_interval), 0.)
        paired_landings = alternating & step_at_pace & self.last_step_at_pace
        impulse_gap = xp.where(paired_landings, xp.abs(step_impulse - self.last_step_impulse), 0.)

        # Credit a short completed gap at pace only when it ends on the opposite
        # foot after a real swing. The production check also observes foot height.
        body_support = xp.any(normal_force_history > 5., 2)
        body_ticks = ticks[:, :, 0]
        last_support = self._last_event(body_support, body_ticks, self.last_body_support)
        prev_support = xp.concatenate((self.last_body_support[:, None], last_support[:, :-1]), 1)
        airborne_age = body_ticks - prev_support - 1
        opposite_landing = ((self.last_side[:, None] == 1) & landed[:, :, 1] & ~loaded[:, :, 0]) | (
            (self.last_side[:, None] == -1) & landed[:, :, 0] & ~loaded[:, :, 1])
        complete_flight = body_support & (prev_support > 0) & (airborne_age >= self.flight_ticks)
        useful_flight = complete_flight & opposite_landing & (airborne_age * self.dt <= .14)
        foot_speed = xp.sqrt(xp.sum(sole_velocity_xy ** 2, 2))
        planted = loaded[:, -1] & (support_age[:, -1] * self.dt >= .040 - 1e-9)
        slip = xp.amax(xp.where(planted, foot_speed, 0.), 1)
        approach = xp.amax(xp.where(physical_strike, self.previous_sole_speed, 0.), 1)
        enough_samples = self.tick >= 2 * self.substeps
        jerk_xy = (angular_xy - 2. * self.previous_angular + self.older_angular) / self.control_dt ** 2
        jerk = xp.where(enough_samples, xp.sqrt(xp.sum(jerk_xy ** 2, 1)), 0.)
        raw_acceleration = (pelvis_velocity_w - self.previous_pelvis_velocity) / self.control_dt
        filtered = self.pelvis_acceleration + self.acceleration_response * (raw_acceleration - self.pelvis_acceleration)
        # Rebase from the first valid velocity pair so a reset is not measured as an impact.
        initial = xp.where(self.tick[:, None] >= self.substeps, raw_acceleration, 0.)
        acceleration = xp.where(enough_samples[:, None], filtered, initial)
        jerk_world = (acceleration - self.pelvis_acceleration) / self.control_dt
        jerk_magnitude = xp.sqrt(xp.sum(jerk_world[:, :2] ** 2, 1) + (.65 * jerk_world[:, 2]) ** 2)
        pelvis_jerk = xp.where(enough_samples, jerk_magnitude, 0.)
        lean = xp.sqrt(xp.sum(gravity_xy ** 2, 1))
        speed_error = (velocity_xy[:, 0] - target_speed) / .38
        terms = {
            'pace': 2.4 * xp.exp(-(speed_error ** 2) - (velocity_xy[:, 1] / .45) ** 2),
            'orientation': -.20 * xp.clip((lean - .23) / .25, 0., 1.5) ** 2,
            'impact': -.30 * xp.clip(impulse / 50., 0., 1.5),
            'impact_peak': -peak_cost,
            'slip': -.12 * xp.clip(slip / .75, 0., 1.5) ** 2,
            'approach': -.08 * xp.clip(approach / 5., 0., 1.5) ** 2,
            'torso_jerk': -.10 * xp.clip(jerk / 400., 0., 1.5) ** 2,
            'pelvis_jerk': -.16 * xp.clip(pelvis_jerk / 160., 0., 1.5) ** 2,
            # Keep the cost per excess N s smaller than the existing total impulse cost.
            'landing_balance': -.18 * xp.clip((impulse_gap - 8.) / 32., 0., 1.5),
            'rhythm': .20 * alternating - .55 * (recent & ~alternating) - .75 * xp.clip(gap / .16, 0., 1.5) ** 2,
            'flight': .15 * pace * xp.sum(useful_flight, 1),
            'residual': -.03 * xp.mean(residual ** 2, 1),
            'action_rate': -.08 * xp.mean((residual - self.previous_residual) ** 2, 1),
        }
        metrics = {
            'forward_speed_m_s': velocity_xy[:, 0],
            'early_landing_peak_n': xp.amax(foot_peak, 1),
            'left_landing_peak_n': confirmed_peaks[:, 0],
            'right_landing_peak_n': confirmed_peaks[:, 1],
            'early_landing_impulse_ns': impulse,
            'touchdown_count': touchdown_count,
            'alternating_count': alternating,
            'directional_gap_ms': 1000. * gap,
            'flight_count': xp.sum(complete_flight, 1),
            'supported_sole_speed_m_s': slip,
            'torso_jerk_rad_s3': jerk,
            'pelvis_jerk_m_s3': pelvis_jerk,
            'landing_impulse_gap_ns': impulse_gap,
        }

        def store(state, values):
            mask = valid if state.ndim == 1 else valid[:, None]
            state[...] = xp.where(mask, values, 0)

        store(self.tick, self.tick + self.substeps)
        store(self.last_loaded, last_loaded[:, -1])
        store(self.last_unloaded, last_unloaded[:, -1])
        store(self.last_landing, last_landing[:, -1])
        store(self.last_body_support, last_support[:, -1])
        store(self.last_step, xp.where(running, xp.where(new_step, step_tick, self.last_step), 0))
        store(self.last_side, xp.where(running, xp.where(new_step, side, self.last_side), 0))
        store(self.last_interval, xp.where(running, xp.where(new_step, xp.where(alternating, interval, 0.), self.last_interval), 0.))
        store(self.last_step_impulse, xp.where(new_step, step_impulse, self.last_step_impulse))
        store(self.last_step_at_pace,
              running & (touchdown_count < 2) & xp.where(new_step, step_at_pace, self.last_step_at_pace))
        store(self.landing_impulse, accumulated_impulse)
        store(self.landing_peak, landing_peak)
        store(self.landing_at_pace, landing_at_pace)
        store(self.older_angular, self.previous_angular)
        store(self.previous_angular, angular_xy)
        store(self.previous_sole_speed, foot_speed)
        store(self.previous_pelvis_velocity, pelvis_velocity_w)
        store(self.pelvis_acceleration, acceleration)
        store(self.previous_residual, residual)
        return ({name: xp.where(valid, value, 0.) for name, value in terms.items()},
                {name: xp.where(valid, value, 0.) for name, value in metrics.items()})
