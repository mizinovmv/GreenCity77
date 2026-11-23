"""Fail-closed verdict for the sidewalk-to-curb episode, computed only from a telemetry trace."""
from green_telemetry.contract import validate_trace

from .street_slice import world_center

EPISODE = dict(min_sidewalk_m=3., hold_s=1., timeout_s=40., corridor_half_width_m=1.5, contact_n=20.,
               ankle_height_m=.045, height_tolerance_m=.03, max_base_speed_m_s=2.5)


def feet_on_top(row, layout, cfg=EPISODE):
    """Return per-foot flags: above the top surface, inside its bounds and loaded."""
    top = layout['boxes'][layout['route']['top']]
    low_x, low_y, height = world_center(layout, [top[0], top[1], top[5]])
    high_x, high_y, _ = world_center(layout, [top[3], top[4], top[5]])
    flags = []
    for index in range(2):
        x, y, z = row['foot_pos'][index * 3:index * 3 + 3]
        inside = low_x <= x <= high_x and low_y <= y <= high_y
        level = abs(z - height - cfg['ankle_height_m']) <= cfg['height_tolerance_m']
        flags.append(inside and level and row['contact_force'][index] >= cfg['contact_n'])
    return flags


def evaluate_episode(meta, records, layout, cfg=EPISODE):
    """Return success only for a valid, unsupported, continuous walk that ends with both feet on top."""
    result = dict(success=False, reason=None, phases=[], reached_top_s=None)

    def fail(reason):
        result['reason'] = reason
        return result

    errors = validate_trace(meta, records)
    if errors:
        result['trace_errors'] = errors[:5]
        return fail('invalid_trace')
    if any(event['kind'] == 'fall' for event in meta['events']):
        return fail('fall')
    if meta.get('external_support') is not False or meta.get('base_writes_after_init') != 0:
        return fail('unproven_free_base')
    rows = [row for row in records if row['physics_step'] % 20 == 0]
    if len(rows) < 2:
        return fail('no_samples')
    curb_x = world_center(layout, [layout['boxes'][layout['route']['curb']][0], 0., 0.])[0]
    start = rows[0]['base_pos']
    phases, hold_started, one_foot = ['sidewalk'], None, False
    for previous, row in zip(rows, rows[1:]):
        elapsed = row['sim_time_s'] - previous['sim_time_s']
        if sum((a - b) ** 2 for a, b in zip(row['base_pos'][:2], previous['base_pos'][:2])) ** .5 > cfg['max_base_speed_m_s'] * elapsed:
            return fail('base_jump')
        if abs(row['base_pos'][1] - start[1]) > cfg['corridor_half_width_m']:
            return fail('left_route')
        if row['sim_time_s'] - rows[0]['sim_time_s'] > cfg['timeout_s']:
            return fail('timeout')
        if 'curb' not in phases and row['base_pos'][0] >= curb_x - .5:
            if row['base_pos'][0] - start[0] < cfg['min_sidewalk_m']:
                return fail('route_skipped')
            phases.append('curb')
        feet = feet_on_top(row, layout, cfg)
        one_foot = one_foot or any(feet)
        if all(feet) and 'curb' in phases:
            if hold_started is None:
                hold_started = row['sim_time_s']
                result['reached_top_s'] = hold_started
                phases.append('top') if 'top' not in phases else None
            if row['sim_time_s'] - hold_started >= cfg['hold_s']:
                phases.append('hold')
                result.update(success=True, phases=phases, reason='success')
                return result
        else:
            hold_started = None
    result['phases'] = phases
    if 'top' in phases:
        return fail('hold_not_reached')
    return fail('one_foot_on_top' if one_foot else 'top_not_reached')
