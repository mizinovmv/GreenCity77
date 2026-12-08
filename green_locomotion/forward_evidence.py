"""Per-episode gait diagnostics, independent of the simulator and reward."""
from dataclasses import dataclass, field


def fallen_from_pose(base_z, gravity_z):
    """Use the same Green fall threshold for scalar telemetry and batched physics."""
    return (base_z < .55) | (gravity_z > -.6)


@dataclass
class GaitEpisode:
    start_x: float
    foot_reference_m: list
    elapsed_s: float = 0.
    displacement_m: float = 0.
    min_height_m: float = float('inf')
    max_tilt_rad: float = 0.
    max_clearance_m: list = field(default_factory=lambda: [0., 0.])
    steps: list = field(default_factory=lambda: [0, 0])
    alternations: int = 0
    fallen: bool = False
    finite: bool = True
    step_events: list = field(default_factory=list)
    _swing_start: list = field(default_factory=lambda: [None, None])
    _swing_clearance: list = field(default_factory=lambda: [0., 0.])
    _swing_invalid: list = field(default_factory=lambda: [False, False])
    _last_landing: int = -1

    def sample(self, time, x, height, tilt, contact, feet_z, fallen, finite):
        if self.fallen or not self.finite:
            return
        self.elapsed_s, self.displacement_m = time, x - self.start_x
        self.min_height_m = min(self.min_height_m, height)
        self.max_tilt_rad = max(self.max_tilt_rad, tilt)
        self.fallen, self.finite = bool(fallen), bool(finite)
        if self.fallen or not self.finite:
            return
        stable = height >= .8 and tilt <= .35
        for foot in range(2):
            if stable and contact[foot]:
                self.foot_reference_m[foot] = min(self.foot_reference_m[foot], feet_z[foot])
            clearance = feet_z[foot] - self.foot_reference_m[foot]
            self.max_clearance_m[foot] = max(self.max_clearance_m[foot], clearance)
            if not stable:
                self._swing_start[foot] = None
                self._swing_invalid[foot] = not contact[foot]
                continue
            if self._swing_invalid[foot]:
                if contact[foot]:
                    self._swing_invalid[foot] = False
                continue
            if not contact[foot] and clearance >= .015:
                if self._swing_start[foot] is None:
                    self._swing_start[foot] = time
                    self._swing_clearance[foot] = clearance
                self._swing_clearance[foot] = max(self._swing_clearance[foot], clearance)
            if contact[foot] and self._swing_start[foot] is not None:
                lift = self._swing_start[foot]
                self._swing_start[foot] = None
                if time - lift + 1e-9 < .066:
                    continue
                self.steps[foot] += 1
                self.step_events.append({'foot': foot, 'lift_s': lift, 'landing_s': time,
                                         'clearance_m': self._swing_clearance[foot],
                                         'landing_height_m': height, 'landing_tilt_rad': tilt})
                if self._last_landing >= 0 and self._last_landing != foot:
                    self.alternations += 1
                self._last_landing = foot

    @property
    def walking_success(self):
        return (self.finite and not self.fallen and self.displacement_m >= 10.
                and self.min_height_m >= .8 and self.max_tilt_rad <= .35
                and min(self.steps) >= 2 and self.alternations >= 3)

    def report(self):
        return {name: (value.copy() if isinstance(value, list) else value)
                for name, value in vars(self).items() if not name.startswith('_')} | {
            'walking_success': self.walking_success}
