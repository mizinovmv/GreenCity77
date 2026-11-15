"""Outcome gates for every frozen-protocol segment; reward is not acceptance."""
import math


def score_segment(rows, command, *, straight=False, stop=False):
    """Rows contain time, body vx/yaw, planar speed, signed straight displacement and fall."""
    if len(rows) < 2 or any(not all(math.isfinite(float(r[k])) for k in
            ('time', 'vx', 'yaw', 'speed', 'displacement')) for r in rows):
        return {'pass': False, 'reason': 'missing or nonfinite data'}
    if any(r['speed'] < abs(r['vx'])-1e-6 or r['speed'] < 0. for r in rows):
        return {'pass': False, 'reason': 'invalid planar speed norm'}
    if any(not 0. < rows[i+1]['time']-r['time'] <= .011 for i, r in enumerate(rows[:-1])):
        return {'pass': False, 'reason': 'nonmonotonic or missing 100 Hz samples'}
    # speed²-vx² is the squared lateral velocity; command vy is always zero.
    rmse = math.sqrt(sum((r['vx']-command[0])**2 + max(0., r['speed']**2-r['vx']**2)
                         for r in rows)/len(rows))
    yaw = math.sqrt(sum((r['yaw']-command[1])**2 for r in rows)/len(rows))
    # Include the bracketing sample: discrete sampling cannot round .99 s up to 1 s.
    held = [r for r in rows if r['time'] >= rows[-1]['time']-1.-1e-9]
    stop_ok = held[-1]['time']-held[0]['time'] >= 1.-1e-9 and all(r['speed'] < .1 for r in held)
    displacement = rows[-1]['displacement'] - rows[0]['displacement']
    progress = displacement * (1. if command[0] >= 0 else -1.)
    passed = rmse <= .2 and yaw <= .25 and not any(r['fall'] for r in rows)
    return {'pass': passed and (not straight or progress >= 10.) and (not stop or stop_ok),
            'speed_rmse': rmse, 'yaw_rmse': yaw, 'signed_progress_m': progress,
            'stop_hold': stop_ok, 'falls': sum(bool(r['fall']) for r in rows)}
