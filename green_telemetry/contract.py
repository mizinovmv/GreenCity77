"""Telemetry contract v1: a 20 ms stream plus real 1 ms samples around events."""
import gzip
import json
import math
from collections import deque

SCHEMA = 'green-telemetry/1'
PHYSICS_DT_S, CONTROL_DT_S = .001, .02
PRE_EVENT_STEPS, POST_EVENT_STEPS = 50, 50
EVENT_KINDS = {'contact_on', 'contact_off', 'fall'}
PARAMETER_STATUS = {'measured', 'assumed'}
COMPONENTS = ('schema', 'scene', 'robot', 'controller', 'simulator')
UNITS = {'sim_time_s': 's', 'joint_pos': 'rad', 'joint_vel': 'rad/s', 'command': 'rad', 'applied_torque': 'N*m',
         'mechanical_power': 'W', 'contact_force': 'N', 'imu_gravity': 'unit vector', 'imu_ang_vel': 'rad/s',
         'base_pos': 'm', 'foot_pos': 'm'}
FRAMES = {'contact_force': 'world, normal force magnitude per foot', 'imu_gravity': 'base', 'imu_ang_vel': 'base',
          'base_pos': 'world', 'foot_pos': 'world, left xyz then right xyz'}
META_FIELDS = ('schema', 'episode_id', 'env_id', 'seed', 'physics_dt_s', 'control_dt_s', 'components', 'joints', 'units',
               'frames', 'parameters', 'unavailable_channels', 'events', 'first_step', 'last_step')
JOINT_FIELDS = ('joint_pos', 'joint_vel', 'command', 'applied_torque', 'torque_saturated', 'speed_saturated', 'mechanical_power')
RECORD_FIELDS = ('physics_step', 'sim_time_s', 'sample', 'task_phase', *JOINT_FIELDS, 'contact_force', 'imu_gravity', 'imu_ang_vel',
                 'base_pos', 'foot_pos')


def _finite(values):
    return all(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) for value in values)


def validate_parameters(parameters):
    errors = []
    if not parameters:
        errors.append('parameters:empty')
    for row in parameters or ():
        name = row.get('name', '?')
        errors += [f'parameter:{name}:missing:{field}' for field in ('name', 'value', 'unit', 'source', 'status') if row.get(field) in (None, '')]
        if row.get('status') not in PARAMETER_STATUS:
            errors.append(f'parameter:{name}:bad_status')
        if row.get('status') == 'measured' and not (row.get('method') and row.get('environment')):
            errors.append(f'parameter:{name}:measurement_without_method')
    return errors


def _validate_record(row, joints, errors):
    step = row.get('physics_step')
    missing = [field for field in RECORD_FIELDS if field not in row]
    if missing:
        errors.append(f'record:{step}:missing:{",".join(missing)}')
        return False
    if row['sample'] != 'physics':
        errors.append(f'record:{step}:not_a_physics_sample')
    for field in JOINT_FIELDS:
        if not isinstance(row[field], list) or len(row[field]) != joints:
            errors.append(f'record:{step}:length:{field}')
            return False
    numeric = [*row['joint_pos'], *row['joint_vel'], *row['command'], *row['applied_torque'], *row['mechanical_power'],
               *row['contact_force'], *row['imu_gravity'], *row['imu_ang_vel'], *row['base_pos'], *row['foot_pos'], row['sim_time_s']]
    if len(row['base_pos']) != 3 or len(row['foot_pos']) != 6:
        errors.append(f'record:{step}:length:position')
        return False
    if not _finite(numeric):
        errors.append(f'record:{step}:nonfinite')
        return False
    for torque, speed, power in zip(row['applied_torque'], row['joint_vel'], row['mechanical_power']):
        if abs(power - torque * speed) > .05 + 1e-3 * abs(torque * speed):
            errors.append(f'record:{step}:power_mismatch')
            break
    return True


def required_steps(meta):
    """Episode bounds, every control step and every physics step inside each event window."""
    first, last = meta['first_step'], meta['last_step']
    stride = round(meta['control_dt_s'] / meta['physics_dt_s'])
    steps = {first, last, *range(first + (-first) % stride, last + 1, stride)}
    for event in meta['events']:
        steps.update(range(max(first, event['step'] - PRE_EVENT_STEPS), min(last, event['step'] + POST_EVENT_STEPS) + 1))
    return steps


def validate_trace(meta, records):
    """Return contract violations. An empty list is the only valid trace."""
    missing = [field for field in META_FIELDS if field not in meta]
    if missing:
        return [f'meta:missing:{field}' for field in missing]
    if meta['schema'] != SCHEMA:
        return [f"meta:unsupported_schema:{meta['schema']}"]
    errors = validate_parameters(meta['parameters'])
    if meta['physics_dt_s'] != PHYSICS_DT_S or meta['control_dt_s'] != CONTROL_DT_S:
        errors.append('meta:bad_rates')
        return errors
    errors += [f'meta:missing_component:{name}' for name in COMPONENTS if not (meta['components'] or {}).get(name)]
    errors += [f'meta:missing_unit:{name}' for name in UNITS if name not in meta['units']]
    errors += [f'meta:missing_frame:{name}' for name in FRAMES if name not in meta['frames']]
    if 'applied_torque' in meta['unavailable_channels']:
        errors.append('meta:applied_torque_unavailable')
    if not meta['joints']:
        errors.append('meta:no_joints')
    for event in meta['events']:
        if event.get('kind') not in EVENT_KINDS or not isinstance(event.get('step'), int):
            errors.append(f'meta:bad_event:{event}')
    if errors:
        return errors
    seen, previous = set(), None
    joints = len(meta['joints'])
    for row in records:
        step = row.get('physics_step')
        if not isinstance(step, int) or isinstance(step, bool):
            errors.append(f'record:bad_step:{step}')
            continue
        if step in seen:
            errors.append(f'record:{step}:duplicate')
        if previous is not None and step <= previous:
            errors.append(f'record:{step}:out_of_order')
        seen.add(step)
        previous = step
        if not _validate_record(row, joints, errors):
            continue
        if abs(row['sim_time_s'] - step * PHYSICS_DT_S) > 1e-7:
            errors.append(f'record:{step}:time_mismatch')
    if not (meta['first_step'] in seen and meta['last_step'] in seen):
        errors.append('trace:missing_episode_bounds')
    absent = required_steps(meta) - seen
    if absent:
        errors.append(f'trace:gaps:{len(absent)}:first={min(absent)}')
    extra = seen - required_steps(meta)
    if extra:
        errors.append(f'trace:unexpected_samples:{len(extra)}:first={min(extra)}')
    return errors


class TraceRecorder:
    """Keep a short physics history and persist control samples and event windows."""

    def __init__(self, stride=20):
        self.stride, self.history = stride, deque(maxlen=PRE_EVENT_STEPS + 1)
        self.records, self.events, self.follow_until = {}, [], -1
        self.first_step, self.last_step = None, None

    def add(self, row):
        step = row['physics_step']
        if self.last_step is not None and step != self.last_step + 1:
            raise ValueError('Physics samples must be consecutive')
        self.first_step = step if self.first_step is None else self.first_step
        self.last_step = step
        if step % self.stride == 0 or step <= self.follow_until or step == self.first_step:
            self.records[step] = row
        self.history.append(row)

    def mark(self, kind):
        if kind not in EVENT_KINDS or self.last_step is None:
            raise ValueError('Bad event')
        self.events.append({'kind': kind, 'step': self.last_step})
        for row in self.history:
            self.records[row['physics_step']] = row
        self.follow_until = max(self.follow_until, self.last_step + POST_EVENT_STEPS)

    def finish(self, meta):
        self.records[self.last_step] = self.history[-1]
        rows = [self.records[step] for step in sorted(self.records)]
        full = {**meta, 'schema': SCHEMA, 'physics_dt_s': PHYSICS_DT_S, 'control_dt_s': CONTROL_DT_S, 'units': UNITS, 'frames': FRAMES,
                'events': self.events, 'first_step': self.first_step, 'last_step': self.last_step}
        return full, rows


def write_trace(path, meta, records):
    with gzip.open(path, 'wt') as stream:
        stream.write(json.dumps(meta) + '\n')
        for row in records:
            stream.write(json.dumps(row, separators=(',', ':')) + '\n')


def read_trace(path):
    with gzip.open(path, 'rt') as stream:
        meta = json.loads(stream.readline())
        return meta, [json.loads(line) for line in stream]
