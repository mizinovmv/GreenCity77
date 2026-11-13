"""Simulator-independent observation contract; see docs/episode-observations.md."""

from dataclasses import dataclass
from math import hypot, isfinite
from typing import Mapping

TOOL_IDS = (
    'handTool_hammer_rubberMallet_a01',
    'handTool_pliers_combination_a01',
    'handTool_screwdriver_phillips_ph2_a01',
    'handTool_wrench_adjustable_a01',
)
Vector3 = tuple[float, float, float]


@dataclass(frozen=True)
class ToolObservation:
    min_C: Vector3
    max_C: Vector3
    released: bool | None
    linear_velocity_W: Vector3
    angular_velocity_W: Vector3


@dataclass(frozen=True)
class Observation:
    base_xy_E: tuple[float, float]
    fallen: bool | None
    forbidden_motion: bool | None
    dt_s: float
    tools: Mapping[str, ToolObservation]


@dataclass(frozen=True)
class EpisodeState:
    phase: str = 'walk'
    consecutive_steps: int = 0
    success: bool = False


def _finite(values, size):
    return (isinstance(values, (tuple, list)) and len(values) == size
            and all(type(v) in (int, float) and isfinite(v) for v in values))


class EpisodeMonitor:
    """Reference evaluator only; runtime temporal state belongs to Arena (#4)."""

    def __init__(self, *, crate_min_C, crate_max_C, dwell_s, linear_limit, angular_limit):
        if (not _finite(crate_min_C, 3) or not _finite(crate_max_C, 3)
                or not all(a < b for a, b in zip(crate_min_C, crate_max_C))
                or not _finite((dwell_s, linear_limit, angular_limit), 3)
                or min(dwell_s, linear_limit, angular_limit) <= 0):
            raise ValueError('Require finite positive limits and a nonempty crate interior')
        self.crate_min_C = tuple(crate_min_C)
        self.crate_max_C = tuple(crate_max_C)
        self.dwell_s = dwell_s
        self.linear_limit = linear_limit
        self.angular_limit = angular_limit
        self._episodes = {}

    def reset(self, env_id, start_xy_E):
        """Clear only this environment, capture its episode origin, and forget dt."""
        if not _finite(start_xy_E, 2):
            raise ValueError('Require finite horizontal episode origin')
        self._episodes[env_id] = (tuple(start_xy_E), None, EpisodeState())

    def _valid(self, obs):
        if (not isinstance(obs, Observation) or not _finite(obs.base_xy_E, 2)
                or type(obs.fallen) is not bool or type(obs.forbidden_motion) is not bool
                or not _finite((obs.dt_s,), 1) or obs.dt_s <= 0
                or not isinstance(obs.tools, Mapping) or set(obs.tools) != set(TOOL_IDS)):
            return False
        for tool in obs.tools.values():
            if (not isinstance(tool, ToolObservation) or type(tool.released) is not bool
                    or not _finite(tool.min_C, 3) or not _finite(tool.max_C, 3)
                    or not all(a <= b for a, b in zip(tool.min_C, tool.max_C))
                    or not _finite(tool.linear_velocity_W, 3)
                    or not _finite(tool.angular_velocity_W, 3)):
                return False
        return True

    def _all_settled_inside(self, tools):
        for tool in tools.values():
            if (not tool.released
                    or not all(c <= t for c, t in zip(self.crate_min_C, tool.min_C))
                    or not all(t <= c for t, c in zip(tool.max_C, self.crate_max_C))
                    or hypot(*tool.linear_velocity_W) >= self.linear_limit
                    or hypot(*tool.angular_velocity_W) >= self.angular_limit):
                return False
        return True

    def update(self, env_id, observation):
        """Consume exactly one control step; return current, nonlatched success.

        Invalid/missing evidence and explicit violations fail until reset. The walk
        milestone latches, but its transition step earns no collection dwell.
        """
        start, dt, state = self._episodes[env_id]
        valid = self._valid(observation)
        if (state.phase == 'failed' or not valid
                or observation.fallen or observation.forbidden_motion
                or (dt is not None and dt != observation.dt_s)):
            state = EpisodeState('failed')
        elif state.phase == 'walk':
            distance = hypot(*(a - b for a, b in zip(observation.base_xy_E, start)))
            state = EpisodeState('collect' if distance >= 10 else 'walk')
        else:
            # Same saturating, reset-on-false semantics as Arena's temporal predicate.
            # Integer ratios preserve a positive duration without float under/overflow.
            dwell_num, dwell_den = self.dwell_s.as_integer_ratio()
            dt_num, dt_den = observation.dt_s.as_integer_ratio()
            numerator, denominator = dwell_num * dt_den, dwell_den * dt_num
            required_steps = (numerator + denominator - 1) // denominator
            count = (min(state.consecutive_steps + 1, required_steps)
                     if self._all_settled_inside(observation.tools) else 0)
            state = EpisodeState('collect', count, count >= required_steps)
        next_dt = observation.dt_s if valid else dt
        self._episodes[env_id] = (start, next_dt, state)
        return state
