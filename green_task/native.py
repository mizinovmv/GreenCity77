"""Native Arena task. Call task.configure(cfg) last in env_cfg_callback."""
import json
import math
import torch
from isaaclab.utils import configclass
from isaaclab.managers import EventTermCfg, TerminationTermCfg
from isaaclab.managers.recorder_manager import RecorderTerm, RecorderTermCfg, RecorderManagerBaseCfg, DatasetExportMode
from isaaclab_arena.tasks.task_base import TaskBase
from isaaclab_arena.tasks.task_termination_cfg import TaskTerminationCfg
from isaaclab_arena.progress_tracking.completion_criteria import CompletionCriteria
from isaaclab_arena.tasks.predicates.temporal import TrueForConsecutiveStepsCfg
from green_task.observations import LiveGeometry, TOOL_PACKAGES
from green_task.task import CollectionRuntime


class CollectionRecorder(RecorderTerm):
    def record_pre_reset(self, env_ids):
        if not hasattr(self._env, 'green_collection'):
            return None, None
        rows = self._env.green_collection.report()
        self._env.extras['green_collection_terminal'] = [rows[int(i)] for i in env_ids]
        print('GREEN_COLLECTION_TERMINAL', json.dumps(self._env.extras['green_collection_terminal']), flush=True)
        return None, None

    def record_post_step(self):
        self._env.extras['green_collection'] = self._env.green_collection.report()
        return None, None


@configclass
class CollectionEvents:
    green_task_reset: EventTermCfg = None


@configclass
class CollectionRecording(RecorderManagerBaseCfg):
    dataset_export_mode = DatasetExportMode.EXPORT_NONE
    green_collection = RecorderTermCfg(class_type=CollectionRecorder)


class GreenCollectionTask(TaskBase):
    """Native ordered walk + simultaneous collection, with one Arena tracker.

    Guard factory is optional for negative diagnostics only: missing guard fails.
    No synthetic success or object/root writes occur in this task implementation.
    """
    def __init__(self, *, guard_factory=None, dwell_s=.5, episode_length_s=120.):
        super().__init__(episode_length_s, 'Walk 10 metres then collect all four SimReady tools')
        assert math.isfinite(dwell_s) and dwell_s > 0
        self.guard_factory, self.dwell_s, self.configured_dt = guard_factory, dwell_s, None

    def configure(self, cfg):
        """Bind temporal duration to the final actual simulation dt and decimation."""
        self.configured_dt = float(cfg.sim.dt * cfg.decimation)
        assert math.isfinite(self.configured_dt) and self.configured_dt > 0
        a, b = float(self.dwell_s).as_integer_ratio()
        c, d = self.configured_dt.as_integer_ratio()
        requirement = cfg.task_progress.success_criteria[0].predicate_sequence[1]
        requirement.required_steps = (a * d + b * c - 1) // (b * c)
        # CompletionCriteria normalizes a separate canonical sequence at construction.
        cfg.task_progress.success_criteria[0].canonical_predicate_sequences['default_sequence'][1][0].required_steps = requirement.required_steps
        return cfg

    def state(self, env):
        if not hasattr(env, 'green_collection'):
            from isaaclab.sim.utils import get_current_stage
            a, b = float(self.dwell_s).as_integer_ratio()
            c, d = float(env.step_dt).as_integer_ratio()
            configured = env.cfg.task_progress.success_criteria[0].canonical_predicate_sequences['default_sequence'][1][0]
            assert configured.required_steps == (a * d + b * c - 1) // (b * c), 'Temporal cfg differs from actual control dt'
            roots = {name: '/World/envs/env_0/' + name for name in TOOL_PACKAGES}
            geometry = LiveGeometry(env, get_current_stage(), roots)
            guard = self.guard_factory(env) if self.guard_factory else None
            env.green_collection = CollectionRuntime(env, geometry, evidence=guard,
                dwell_s=self.dwell_s, own_tracker=False)
            env.green_collection_guard = guard
            env.green_collection_tick = torch.full((env.num_envs,), env.common_step_counter, device=env.device, dtype=torch.long)
        return env.green_collection

    def sample(self, env):
        state = self.state(env)
        pending = (env.green_collection_tick != env.common_step_counter).nonzero().flatten()
        if pending.numel():
            state.sample(pending)
            env.green_collection_tick[pending] = env.common_step_counter
        return state

    def reset(self, env, env_ids):
        state = self.state(env)
        state.reset(env_ids)
        if env.green_collection_guard is not None:
            env.green_collection_guard.reset(env_ids)
        env.green_collection_tick[env_ids] = env.common_step_counter

    def walk(self, env):
        state = self.sample(env)
        return state.walk & ~state.failed

    def collected(self, env):
        state = self.sample(env)
        return state.settled & ~state.failed

    def failed(self, env):
        return self.sample(env).failed

    def get_termination_cfg(self):
        criteria = CompletionCriteria('walk_then_collect', predicate_sequence=[self.walk,
            TrueForConsecutiveStepsCfg(self.collected, 1)], parent_subtask_idx=0)
        return TaskTerminationCfg(self.episode_length_s, success=[criteria],
            failures={'task_evidence_failure': TerminationTermCfg(func=self.failed)},
            desired_subtask_success_state=[True])

    def get_events_cfg(self):
        return CollectionEvents(green_task_reset=EventTermCfg(func=self.reset, mode='reset'))

    def get_recorder_term_cfg(self):
        return CollectionRecording()

    def get_scene_cfg(self):
        return None

    def get_mimic_env_cfg(self, arm_mode):
        return None

    def get_metrics(self):
        return []
