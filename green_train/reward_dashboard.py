"""TensorBoard and machine-readable reward evidence on the environment transition axis."""
import json
from collections import defaultdict

from .trailer_motion import EXERCISES


REWARD_GROUPS = {
    'tracking': ('track_linear', 'track_yaw', 'track_height', 'track_tilt', 'track_joints', 'alive'),
    'choreography': ('single_stance', 'swing_height', 'step_timing', 'planted_stop', 'gesture_control'),
    'stability': ('vertical_speed', 'body_rock', 'foot_slip', 'support_slip', 'stumble', 'fall_penalty'),
    'effort_and_smoothness': ('action_rate', 'action_acceleration', 'torque', 'torque_margin', 'bus_power',
                              'mechanical_effort', 'stay_near_original'),
}
GESTURE_METRICS = ('gesture_support', 'gesture_pose_span_rad', 'elbow_pulses', 'hand_above_shoulder_s')


def reward_scalars(terms):
    group = {name: sum(terms[key] for key in keys) for name, keys in REWARD_GROUPS.items()}
    return {'Reward/total': sum(group.values()), **{f'Reward/{k}': v for k, v in group.items()},
            **{f'RewardTerms/{k}': v for k, v in terms.items()}}


class RewardDashboard:
    def __init__(self, output, metadata, interval=120):
        from torch.utils.tensorboard import SummaryWriter
        self.output, self.interval = output, interval
        self.writer = SummaryWriter(str(output / 'rewards'), flush_secs=15)
        self.writer.add_text('Run/provenance', '```json\n' + json.dumps(metadata, indent=2) + '\n```', 0)
        self.writer.add_custom_scalars({
            'Reward': {
                'Mean reward per transition': ['Multiline', ['Reward/total']],
                'Signed contributions': ['Multiline', [f'Reward/{key}' for key in REWARD_GROUPS]],
                'Contact and gestures': ['Multiline', ['RewardTerms/step_timing', 'RewardTerms/planted_stop', 'RewardTerms/gesture_control']],
            },
            'Physical motion': {
                'Speed error and stance slip [m/s]': ['Multiline', ['Motion/speed_error_mps', 'Motion/stance_slip_mps']],
                'Stationary support and alternating landings': ['Multiline', ['Motion/stationary_support', 'Motion/alternating_landings']],
                'Exercise success so far': ['Multiline', [f'Episodes/{name}/success' for name in EXERCISES]],
                'Fall fraction so far': ['Multiline', [f'Episodes/{name}/fall' for name in EXERCISES]],
                'Harbor elbow pulses per episode': ['Multiline', ['Episodes/harbor_signal/elbow_pulses']],
            },
        })
        self.window, self.total = {}, {}
        self.cohorts = {name: {} for name in EXERCISES}
        self.controls = self.transitions = 0
        self.flushed_controls = 0

    def observe(self, terms, active, physical):
        import torch
        by_mask = defaultdict(list)
        for name, (values, mask) in {**{k: (v, active) for k, v in reward_scalars(terms).items()}, **physical}.items():
            by_mask[id(mask)].append((name, values, mask))
        for entries in by_mask.values():
            names, values, masks = zip(*entries)
            mask = masks[0]
            columns = torch.stack(values, dim=1)
            sums = torch.where(mask[:, None], columns, 0.).sum(0)
            count = mask.sum()
            for name, value in zip(names, sums.unbind()):
                if name not in self.window:
                    self.window[name] = [value.clone(), count.clone()]
                else:
                    self.window[name][0].add_(value)
                    self.window[name][1].add_(count)
        self.controls += 1

    def episodes(self, exercise, finished, values):
        import torch
        selected = finished.nonzero().flatten()
        rows = torch.stack([exercise[selected], *(value[selected] for value in values.values())], dim=-1).cpu().tolist()
        for group, *row in rows:
            cohort = self.cohorts[EXERCISES[int(group)]]
            for key, value in zip(values, row):
                if int(group) < 2 and key in GESTURE_METRICS:
                    continue
                pair = cohort.setdefault(key, [0., 0])
                pair[0] += value
                pair[1] += 1

    def _episodes(self):
        summary = {}
        for name, metrics in self.cohorts.items():
            vals = {key: total / count for key, (total, count) in metrics.items()}
            summary[name] = {'completed': metrics.get('fall', (0, 0))[1], **vals}
        return summary

    def flush(self, force=False):
        import torch
        if self.controls == self.flushed_controls or not (force or self.controls % self.interval == 0):
            return
        names = list(self.window)
        data = torch.stack([torch.stack(self.window[name]) for name in names]).cpu().tolist()
        window = dict(zip(names, data))
        self.transitions += int(window['Reward/total'][1])
        metrics = {}
        for name, (total, count) in window.items():
            cumulative = self.total.setdefault(name, [0., 0])
            cumulative[0] += total
            cumulative[1] += int(count)
            if count:
                metrics[name] = total / count
            if name.startswith(('Motion/', 'Drive/')):
                metrics[f'Samples/{name}'] = int(count)
        episodes = self._episodes()
        for name, values in episodes.items():
            metrics.update({f'Episodes/{name}/{key}': value for key, value in values.items()})
        for name, value in metrics.items():
            self.writer.add_scalar(name, value, self.transitions)
        self.writer.flush()
        with (self.output / 'reward-progress.jsonl').open('a') as history:
            history.write(json.dumps({'transitions': self.transitions, 'controls': self.controls, 'metrics': metrics}, allow_nan=False) + '\n')
        self.window.clear()
        self.flushed_controls = self.controls

    def close(self):
        try:
            self.flush(force=True)
            report = {'controls': self.controls, 'transitions': self.transitions, 'episodes': self._episodes(),
                      'metrics': {key: total / count for key, (total, count) in self.total.items() if count},
                      'samples': {key: count for key, (_, count) in self.total.items() if key.startswith(('Motion/', 'Drive/'))}}
            (self.output / 'reward-summary.json').write_text(json.dumps(report, allow_nan=False, indent=2) + '\n')
        finally:
            self.writer.close()
