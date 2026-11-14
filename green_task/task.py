"""Arena runtime authority for Green collection; construct after real env.reset()."""
from math import hypot, isfinite
import torch
from isaaclab_arena.progress_tracking.completion_criteria import CompletionCriteria
from isaaclab_arena.progress_tracking.progress_tracker import ProgressTracker
from isaaclab_arena.tasks.predicates.temporal import TrueForConsecutiveStepsCfg
from green_task.observations import INTERIOR, TOOL_PACKAGES, tensor


class CollectionRuntime:
    """Advance once after each native step, before reset; read reports without stepping.

    evidence(env) must return per-env dictionaries: explicit forbidden_motion and
    released[package] booleans from a verified scoped write/constraint/contact guard.
    Missing instrumentation fails closed. This slice does not certify a guard.
    Use an Arena environment without another task tracker; never run two counters.
    """
    def __init__(self, env, geometry, *, evidence=None, dwell_s=.5,
                 linear_limit=.05, angular_limit=.1, min_base_height=.45, own_tracker=True):
        assert not own_tracker or getattr(env, 'progress_tracker', None) is None, 'Tracker already owned'
        self.own_tracker = own_tracker
        self.env, self.geometry, self.evidence = env, geometry, evidence
        self.dt = float(env.step_dt)
        limits = (self.dt, dwell_s, linear_limit, angular_limit, min_base_height)
        assert all(isfinite(v) and v > 0 for v in limits), 'Finite positive task limits required'
        self.linear_limit, self.angular_limit, self.min_base_height = limits[2:]
        self.failed = torch.ones(env.num_envs, dtype=torch.bool, device=env.device)
        self.walk = torch.zeros_like(self.failed)
        self.settled = torch.zeros_like(self.failed)
        self.origin = torch.zeros((env.num_envs, 2), device=env.device)
        self.last = torch.full((env.num_envs,), -1, dtype=torch.long, device=env.device)
        self.reasons = ['not_reset'] * env.num_envs
        self.distance, self.collected = [0.] * env.num_envs, [[] for _ in range(env.num_envs)]
        a, b = float(dwell_s).as_integer_ratio()
        c, d = self.dt.as_integer_ratio()
        required = (a * d + b * c - 1) // (b * c)
        # One sequence: Arena permits at most one advance, hence zero transition dwell.
        criteria = CompletionCriteria('walk_then_collect', predicate_sequence=[
            lambda _: self.walk & ~self.failed,
            TrueForConsecutiveStepsCfg(lambda _: self.settled & ~self.failed, required)], parent_subtask_idx=0)
        self.tracker = (ProgressTracker([criteria], env.num_envs, env.device,
                                      desired_subtask_success_state=[True]) if own_tracker else None)
        self.reset(list(range(env.num_envs)))

    def reset(self, env_ids):
        """Call after native scene reset for exactly these IDs; initialization is setup."""
        ids = torch.as_tensor(env_ids, device=self.env.device, dtype=torch.long)
        xy = tensor(self.env.scene['robot'].data.root_link_pose_w)[ids, :2]
        assert torch.isfinite(xy).all(), 'Nonfinite reset origin'
        self.origin[ids] = xy
        self.failed[ids], self.walk[ids], self.settled[ids], self.last[ids] = False, False, False, -1
        if self.own_tracker:
            self.tracker.reset(ids)
        for i in ids.tolist():
            self.reasons[i], self.distance[i], self.collected[i] = 'walk', 0., []

    def sample(self, env_ids=None):
        """Consume fresh consecutive physical samples; no temporal state advances here."""
        env = self.env
        steps = tensor(env.episode_length_buf).clone()
        ids = (torch.arange(env.num_envs, device=env.device) if env_ids is None
               else torch.as_tensor(env_ids, device=env.device, dtype=torch.long))
        selected = torch.zeros(env.num_envs, device=env.device, dtype=torch.bool)
        selected[ids] = True
        fresh = (steps == self.last + 1) | (self.last < 0)
        invalid_clock = selected & (~fresh | (not isfinite(float(env.step_dt)) or float(env.step_dt) != self.dt))
        self.failed |= invalid_clock
        for i in invalid_clock.nonzero().flatten().tolist():
            self.reasons[i] = 'invalid_control_clock'
        if not fresh[ids].all():
            raise RuntimeError('Stale/skipped control step; affected episodes failed, reset required')
        self.last[ids] = steps[ids]
        try:
            tools = self.geometry.sample()
            assert set(tools) == set(TOOL_PACKAGES.values())
            evidence = self.evidence(env) if self.evidence else [{} for _ in range(env.num_envs)]
            assert len(evidence) == env.num_envs
        except (AssertionError, ValueError, KeyError, RuntimeError):
            tools, evidence = {}, [{} for _ in range(env.num_envs)]
        pose = tensor(env.scene['robot'].data.root_link_pose_w)
        gravity = tensor(env.scene['robot'].data.projected_gravity_b)
        for i in ids.tolist():
            self.collected[i] = []
            try:
                assert torch.isfinite(pose[i]).all() and torch.isfinite(gravity[i]).all()
                fallen = bool(pose[i, 2] - env.scene.env_origins[i, 2] < self.min_base_height or gravity[i, 2] > -.5)
                if fallen:
                    self.failed[i], self.reasons[i] = True, 'fallen'
                    continue
                assert type(evidence[i].get('forbidden_motion')) is bool
                forbidden = evidence[i]['forbidden_motion']
                if forbidden:
                    self.failed[i], self.reasons[i] = True, 'forbidden_motion'
                    continue
                self.distance[i] = float((pose[i, :2] - self.origin[i]).norm())
                for package in TOOL_PACKAGES.values():
                    tool = tools[package][i]
                    released = evidence[i].get('released', {}).get(package)
                    assert type(released) is bool
                    low, high = tool['min_C'], tool['max_C']
                    assert len(low) == len(high) == 3 and all(isfinite(v) for v in (*low, *high))
                    assert all(a <= b for a, b in zip(low, high))
                    speeds = [tool['linear_velocity_W'], tool['angular_velocity_W']]
                    assert all(len(v) == 3 and all(isfinite(x) for x in v) for v in speeds)
                    if (released and all(c <= t for c, t in zip(INTERIOR[0], low))
                            and all(t <= c for t, c in zip(high, INTERIOR[1]))
                            and hypot(*speeds[0]) < self.linear_limit and hypot(*speeds[1]) < self.angular_limit):
                        self.collected[i].append(package)
                reason = 'fallen' if fallen else 'forbidden_motion' if forbidden else None
            except (AssertionError, KeyError, TypeError, IndexError, ValueError):
                reason = 'invalid_or_missing_evidence'
            if reason:
                self.failed[i], self.reasons[i] = True, reason
            self.walk[i] = self.distance[i] >= 10.
            self.settled[i] = len(self.collected[i]) == 4
    @property
    def progress(self):
        return self.tracker if self.own_tracker else self.env.progress_tracker

    def step(self):
        """External diagnostic mode only; native TaskBase uses its own tracker."""
        assert self.own_tracker, "Native task progress belongs to Arena"
        self.sample()
        self.progress.step(self.env, tensor(self.env.episode_length_buf))
        return self.report()

    def report(self):
        complete = self.progress.get_subtask_completion()[:, 0]
        success = self.progress.is_complete() & ~self.failed
        events = self.progress.get_events()
        return [dict(env_id=i, phase='failed' if self.failed[i] else 'collect' if events[i] else 'walk',
            displacement_m=self.distance[i], collected=self.collected[i], success=bool(success[i]),
            reason=self.reasons[i] if self.failed[i] else 'success' if success[i] else 'collect' if events[i] else 'walk',
            completion_recorded=bool(complete[i]), temporal=self.progress.get_consecutive_step_summary(i))
            for i in range(self.env.num_envs)]
