"""Force-aware motion rewards for the native Green courier."""

from math import ceil, isclose


class CourierReward:
    """Track each environment's gait at the physics rate.

    Physics samples are oldest first, with positive normal force in newtons for
    the left and right feet. Base velocities are body-frame and foot velocities
    are world-frame. Speed targets are actual m/s, including the start and stop
    envelope. Residual commands are normalized to their joint limits.
    """

    def __init__(self, xp, count, *, physics_dt, control_dt, device=None):
        self.xp, self.count, self.dt, self.control_dt = xp, count, physics_dt, control_dt
        self.substeps = round(control_dt / physics_dt)
        if self.substeps < 1 or not isclose(self.substeps * physics_dt, control_dt):
            raise ValueError('Control period must contain whole physics steps')
        self.impact_ticks = ceil(.040 / physics_dt - 1e-9)
        self.swing_ticks = ceil(.066 / physics_dt - 1e-9)
        self.contact_ticks = ceil(.070 / physics_dt - 1e-9)
        self.flight_ticks = ceil(.024 / physics_dt - 1e-9)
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
        self.previous_residual = None
        self._state = (
            self.tick, self.last_loaded, self.last_unloaded, self.last_landing, self.last_body_support,
            self.last_step, self.last_side, self.last_interval, self.previous_angular,
            self.older_angular, self.previous_sole_speed,
        )

    def reset(self, ids):
        """Clear selected episode histories without touching neighboring rows."""
        for value in self._state:
            value[ids] = 0
        if self.previous_residual is not None:
            self.previous_residual[ids] = 0

    def _last_event(self, hit, ticks, previous):
        xp = self.xp
        samples = xp.where(hit, ticks, previous[:, None, ...])
        # Torch returns both values and indices. NumPy provides the same prefix
        # maximum through the ufunc, which lets local tests run without Torch.
        if hasattr(xp, 'cummax'):
            return xp.cummax(samples, 1).values
        return xp.maximum.accumulate(samples, axis=1)

    def step(self, *, target_speed, velocity_xy, gravity_xy, angular_xy, sole_velocity_xy,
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
        peak = xp.amax(xp.amax(early_force, 2), 1)
        impulse = xp.sum(xp.sum(early_force, 2), 1) * self.dt

        # The first sustained support after an actual swing confirms a landing.
        confirmed = loaded & (support_age == self.contact_ticks) & (landing_age == self.contact_ticks - 1)
        touchdown_tick = xp.amax(xp.where(confirmed, last_landing, 0), 1)
        touchdown_count = xp.sum(touchdown_tick > 0, 1)
        side = xp.where(touchdown_tick[:, 0] > 0, 1, -1)
        running = target_speed >= 1.45
        new_step = (touchdown_count == 1) & running
        interval = (xp.amax(touchdown_tick, 1) - self.last_step) * self.dt
        recent = new_step & (self.last_step > 0) & (interval <= .85)
        alternating = recent & (side != self.last_side) & (interval >= .16) & (interval <= .72)
        gap = xp.where(alternating & (self.last_interval > 0.), xp.abs(interval - self.last_interval), 0.)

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
        pace = running & (velocity_xy[:, 0] >= .8 * target_speed)

        foot_speed = xp.sqrt(xp.sum(sole_velocity_xy ** 2, 2))
        planted = loaded[:, -1] & (support_age[:, -1] * self.dt >= .040 - 1e-9)
        slip = xp.amax(xp.where(planted, foot_speed, 0.), 1)
        approach = xp.amax(xp.where(xp.any(landed, 1), self.previous_sole_speed, 0.), 1)
        jerk_xy = (angular_xy - 2. * self.previous_angular + self.older_angular) / self.control_dt ** 2
        jerk = xp.where(self.tick >= 2 * self.substeps, xp.sqrt(xp.sum(jerk_xy ** 2, 1)), 0.)
        lean = xp.sqrt(xp.sum(gravity_xy ** 2, 1))
        speed_error = (velocity_xy[:, 0] - target_speed) / .38
        terms = {
            'pace': 2.4 * xp.exp(-(speed_error ** 2) - (velocity_xy[:, 1] / .45) ** 2),
            'orientation': -.20 * xp.clip((lean - .23) / .25, 0., 1.5) ** 2,
            'impact': -.30 * xp.clip(impulse / 50., 0., 1.5) - .12 * xp.clip(peak / 6000., 0., 1.5) ** 2,
            'slip': -.12 * xp.clip(slip / .75, 0., 1.5) ** 2,
            'approach': -.08 * xp.clip(approach / 5., 0., 1.5) ** 2,
            'torso_jerk': -.10 * xp.clip(jerk / 400., 0., 1.5) ** 2,
            'rhythm': .20 * alternating - .55 * (recent & ~alternating) - .75 * xp.clip(gap / .16, 0., 1.5) ** 2,
            'flight': .15 * pace * xp.sum(useful_flight, 1),
            'residual': -.03 * xp.mean(residual ** 2, 1),
            'action_rate': -.08 * xp.mean((residual - self.previous_residual) ** 2, 1),
        }
        metrics = {
            'forward_speed_m_s': velocity_xy[:, 0],
            'early_landing_peak_n': peak,
            'early_landing_impulse_ns': impulse,
            'touchdown_count': touchdown_count,
            'alternating_count': alternating,
            'directional_gap_ms': 1000. * gap,
            'flight_count': xp.sum(complete_flight, 1),
            'supported_sole_speed_m_s': slip,
            'torso_jerk_rad_s3': jerk,
        }

        def store(state, values):
            mask = valid if state.ndim == 1 else valid[:, None]
            state[...] = xp.where(mask, values, 0)

        store(self.tick, self.tick + self.substeps)
        store(self.last_loaded, last_loaded[:, -1])
        store(self.last_unloaded, last_unloaded[:, -1])
        store(self.last_landing, last_landing[:, -1])
        store(self.last_body_support, last_support[:, -1])
        store(self.last_step, xp.where(running, xp.where(new_step, xp.amax(touchdown_tick, 1), self.last_step), 0))
        store(self.last_side, xp.where(running, xp.where(new_step, side, self.last_side), 0))
        store(self.last_interval, xp.where(running, xp.where(new_step, xp.where(alternating, interval, 0.), self.last_interval), 0.))
        store(self.older_angular, self.previous_angular)
        store(self.previous_angular, angular_xy)
        store(self.previous_sole_speed, foot_speed)
        store(self.previous_residual, residual)
        return ({name: xp.where(valid, value, 0.) for name, value in terms.items()},
                {name: xp.where(valid, value, 0.) for name, value in metrics.items()})
