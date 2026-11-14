"""Scoped rollout mutation interception; unknown native grasp evidence stays unknown."""
from contextlib import contextmanager
from functools import wraps
import inspect
import re
from green_task.observations import TOOL_PACKAGES, tensor


class ForbiddenWrite(RuntimeError):
    pass


class RolloutGuard:
    """Install before exposing a policy to a scene, in one isolated simulator process.

    Intercepts public asset state writers AND each existing native tensor setter.
    Scene USD notices catch transient attachments/pose/gravity/physics edits even
    when reverted before the next control sample. Only joint targets/actuation
    remain allowed during rollout. Reset scopes admit exactly selected env IDs.
    Not a Python sandbox: direct C++ handles/new views outside these hooks remain
    uncovered. Absence of a denied write alone never certifies forbidden=False.
    A native_probe must independently certify coverage and native grasp/contact
    state per env; without it evidence remains None and the task fails closed.
    """
    def __init__(self, env, native_probe=None):
        from pxr import Tf, Usd
        from isaaclab.sim.utils import get_current_stage
        self.env, self.native_probe, self.allowed = env, native_probe, None
        self.violations = [[] for _ in range(env.num_envs)]
        self.coverage, self.restorations, self.wrappers = [], [], []
        stage = get_current_stage()
        self.notice = Tf.Notice.Register(Usd.Notice.ObjectsChanged, self._changed, stage)
        for name in ('robot', *TOOL_PACKAGES, 'crate', 'workbench'):
            asset = env.scene[name]
            for method in dir(asset):
                if ((method.startswith('write_') and method != 'write_data_to_sim')
                        or method.startswith('set_external_')):
                    original = getattr(asset, method)
                    if callable(original):
                        self._wrap(asset, method, original, high_level=True)
            view = asset.root_view
            assert view.count == env.num_envs, 'Reset index mapping needs explicit backend verification'
            for method in dir(view):
                if method.startswith(('set_', 'apply_')):
                    if name == 'robot' and method in {'set_dof_position_targets', 'set_dof_velocity_targets', 'set_dof_actuation_forces'}:
                        continue
                    if name != 'robot' and method == 'set_dof_actuation_forces':
                        original = getattr(view, method)
                        self._wrap(view, method, original, high_level=False, zero_only=True)
                        continue
                    original = getattr(view, method)
                    if callable(original):
                        self._wrap(view, method, original, high_level=False)
        original_reset = env._reset_idx
        @wraps(original_reset)
        def scoped_reset(env_ids):
            with self.setup(env_ids):
                return original_reset(env_ids)
        env._reset_idx = scoped_reset
        self.restorations.append((env, '_reset_idx', original_reset))
        self.wrappers.append((env, '_reset_idx', scoped_reset))

    def _ids(self, ids):
        if ids is None:
            return set(range(self.env.num_envs))
        if isinstance(ids, slice):
            return set(range(self.env.num_envs)[ids])
        value = tensor(ids)
        if hasattr(value, 'numpy') and not hasattr(value, 'tolist'):
            value = value.numpy()
        return {int(i) for i in (value.tolist() if hasattr(value, 'tolist') else value)}

    def _reject(self, ids, operation):
        for i in ids:
            self.violations[i].append(operation)
        raise ForbiddenWrite(operation)

    def _wrap(self, owner, name, original, *, high_level, zero_only=False):
        signature = inspect.signature(original)
        @wraps(original)
        def wrapped(*args, **kwargs):
            bound = signature.bind(*args, **kwargs)
            ids = self._ids(bound.arguments.get('env_ids' if high_level else 'indices'))
            zero_flush = False
            if zero_only:
                value = tensor(next(iter(bound.arguments.values())))
                if hasattr(value, 'numpy') and not hasattr(value, 'tolist'):
                    value = value.numpy()
                zero_flush = bool((value == 0).all())
            if not zero_flush and (self.allowed is None or not ids <= self.allowed):
                self._reject(ids, name)
            return original(*args, **kwargs)
        setattr(owner, name, wrapped)
        assert getattr(owner, name) is wrapped, f'Uninstrumented writer {name}'
        self.wrappers.append((owner, name, wrapped))
        self.coverage.append(type(owner).__name__ + '.' + name)
        self.restorations.append((owner, name, original))

    def _changed(self, notice, sender):
        for path in (*notice.GetResyncedPaths(), *notice.GetChangedInfoOnlyPaths()):
            match = re.search(r'/env_(\d+)(?:/|\.|$)', str(path))
            ids = {int(match[1])} if match else set(range(self.env.num_envs))
            affected = ids if self.allowed is None else ids - self.allowed
            for i in affected:
                self.violations[i].append('USD:' + str(path))

    @contextmanager
    def setup(self, env_ids):
        """Trusted initialization/reset only; never expose this capability to a policy."""
        previous, selected = self.allowed, self._ids(env_ids)
        assert previous is None, 'Nested setup scopes are not supported'
        self.allowed = selected
        try:
            yield
        finally:
            self.allowed = previous

    def reset(self, env_ids):
        selected = self._ids(env_ids)
        for i in selected:
            self.violations[i].clear()
        if self.native_probe is not None and hasattr(self.native_probe, 'reset'):
            self.native_probe.reset(selected)

    def __call__(self, env):
        native = self.native_probe(env) if self.native_probe else [{} for _ in self.violations]
        result = []
        for i, violations in enumerate(self.violations):
            record = native[i]
            covered = record.get('coverage_complete') is True
            result.append(dict(forbidden_motion=True if violations else False if covered else None,
                released={p: record.get('released', {}).get(p) if covered else None for p in TOOL_PACKAGES.values()}))
        return result

    def close(self):
        self.notice.Revoke()
        for owner, name, original in reversed(self.restorations):
            setattr(owner, name, original)
