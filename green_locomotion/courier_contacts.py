"""Causal stance and impact measurements using native contact-force samples."""

from math import ceil


class CourierContacts:
    """Measure sustained foot landings on the same basis as the city recording audit.

    A single unloaded sample between loaded samples is part of the stance. The
    one-sample lookahead delays confirmation while preserving the original onset
    tick and force measurements. All histories are isolated per environment.
    """

    def __init__(self, xp, count, *, physics_dt, device=None):
        self.xp, self.count, self.dt = xp, count, physics_dt
        self.impact_samples = ceil(.040 / physics_dt - 1e-9)
        self.swing_samples = ceil(.066 / physics_dt - 1e-9)
        self.support_samples = ceil(.070 / physics_dt - 1e-9)
        self.options = {} if device is None else {'device': device}
        self.tick = xp.zeros(count, dtype=xp.int64, **self.options)
        self.force_tail = xp.zeros((count, 2, 2), dtype=xp.float32, **self.options)
        self.unloaded_at = xp.zeros((count, 2), dtype=xp.int64, **self.options)
        self.supported_at = xp.zeros_like(self.unloaded_at)
        self.landing_at = xp.zeros_like(self.unloaded_at)
        self.new_swing = self.landing_at != 0
        self.landing_peak = xp.zeros((count, 2), dtype=xp.float32, **self.options)
        self.landing_impulse = xp.zeros_like(self.landing_peak)

    def reset(self, ids):
        for state in (self.tick, self.force_tail, self.unloaded_at, self.supported_at,
                      self.landing_at, self.new_swing, self.landing_peak, self.landing_impulse):
            state[ids] = 0

    def _latest_event(self, event, ticks, preceding):
        xp = self.xp
        samples = xp.where(event, ticks, preceding[:, None])
        if hasattr(xp, 'cummax'):
            return xp.cummax(samples, 1).values
        return xp.maximum.accumulate(samples, axis=1)

    def step(self, forces, valid):
        """Return onset ticks, first-40-ms peak (N) and impulse (N s) for each foot.

        Supply one chronological control block with shape [environment, substep,
        foot]. Each output has shape [environment, foot] and is zero without a
        confirmed landing. Ticks start at one in each reset environment.
        """
        xp = self.xp
        if forces.ndim != 3 or forces.shape[0] != self.count or forces.shape[2] != 2 or not forces.shape[1]:
            raise ValueError('Expected chronological normal forces for both courier feet')
        if valid.shape != (self.count,):
            raise ValueError('Expected one validity flag per courier environment')

        substeps = forces.shape[1]
        offsets = xp.arange(substeps, dtype=xp.int64, **self.options)
        ticks = self.tick[:, None, None] + offsets[None, :, None]
        samples = xp.concatenate((self.force_tail, forces), 1)
        loaded = samples > 25.
        supported = loaded[:, 1:-1] | (loaded[:, :-2] & loaded[:, 2:])
        unloaded = self._latest_event(~supported, ticks, self.unloaded_at)
        age = ticks - unloaded
        onsets = xp.where(supported, ticks - age + 1, 0)

        # A replant still extends the last sustained support. A short fragment
        # leaves that clock intact so it cannot invalidate the subsequent swing.
        sustained = self._latest_event(age >= self.support_samples, ticks, self.supported_at)
        preceding_support = xp.concatenate((self.supported_at[:, None], sustained[:, :-1]), 1)
        starts_after_swing = (age == 1) & (
            (preceding_support == 0) | (ticks - preceding_support - 1 >= self.swing_samples)
        )
        confirmed = xp.amax(xp.where(age == self.support_samples, onsets, 0), 1)

        # Measure the landing that confirmed in this block and preserve force
        # history for the stance still in progress at the end of the block.
        events = xp.stack((confirmed, onsets[:, -1]), 2)
        in_event = (onsets[..., None] == events[:, None]) & (events[:, None] > 0)
        early = xp.where(in_event & (age[..., None] <= self.impact_samples), samples[:, 1:-1, :, None], 0.)
        from_preceding_block = (self.landing_at[..., None] == events) & (events > 0)
        eligible = xp.any(in_event & starts_after_swing[..., None], 1) | (from_preceding_block & self.new_swing[..., None])
        peak = xp.maximum(xp.amax(early, 1), xp.where(from_preceding_block, self.landing_peak[..., None], 0.))
        impulse = xp.sum(early, 1) * self.dt + xp.where(from_preceding_block, self.landing_impulse[..., None], 0.)

        keep = valid[:, None]
        self.tick[...] = xp.where(valid, self.tick + substeps, 0)
        self.force_tail[...] = xp.where(keep[..., None], samples[:, -2:], 0.)
        self.unloaded_at[...] = xp.where(keep, unloaded[:, -1], 0)
        self.supported_at[...] = xp.where(keep, sustained[:, -1], 0)
        self.landing_at[...] = xp.where(keep, events[..., 1], 0)
        self.new_swing[...] = keep & eligible[..., 1]
        self.landing_peak[...] = xp.where(keep, peak[..., 1], 0.)
        self.landing_impulse[...] = xp.where(keep, impulse[..., 1], 0.)

        report = keep & eligible[..., 0]
        return xp.where(report, confirmed, 0), xp.where(report, peak[..., 0], 0.), xp.where(report, impulse[..., 0], 0.)
