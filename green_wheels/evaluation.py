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


class EpisodeExposure:
    """Count fixed control exposure, every terminal and right-censored remainder."""
    def __init__(self, count, steps, dt):
        if count < 1 or steps < 1 or dt <= 0 or not math.isfinite(dt):
            raise ValueError('Positive finite exposure required')
        self.count, self.steps, self.dt = count, steps, dt
        self.control = 0
        self.ages = [0]*count
        self.first = [None]*count
        self.completed = []

    def record(self, done, falls, failures, timeouts):
        if self.control >= self.steps or any(len(x) != self.count for x in (done, falls, failures, timeouts)):
            raise ValueError('Invalid exposure or population')
        self.control += 1
        for i in range(self.count):
            self.ages[i] += 1
            if (falls[i] or failures[i] or timeouts[i]) and not done[i]:
                raise ValueError('Failure/timeout without terminal')
            if (done[i] and not (falls[i] or failures[i] or timeouts[i])) or (failures[i] and timeouts[i]):
                raise ValueError('Unclassified terminal or native failure with timeout bootstrap')
            if done[i]:
                row = dict(env=i, control=self.control, duration_s=self.ages[i]*self.dt,
                           fall=bool(falls[i]), native_failure=bool(failures[i]),
                           timeout=bool(timeouts[i]), survived=False)
                self.completed.append(row)
                if self.first[i] is None:
                    self.first[i] = row
                self.ages[i] = 0

    def finish(self, protocol):
        if self.control != self.steps:
            raise ValueError('Incomplete exposure')
        horizon = self.steps*self.dt
        first = [row if row is not None else dict(env=i, duration_s=horizon, fall=False,
                 native_failure=False, timeout=False, survived=True) for i, row in enumerate(self.first)]
        # A clean timeout exactly at horizon is a full-horizon survivor.
        first = [dict(row, survived=(row['duration_s'] >= horizon and
                 not row['fall'] and not row['native_failure'])) for row in first]
        return dict(protocol=protocol, count=self.count, steps=self.steps, dt=self.dt,
                    first=first, completed=self.completed, terminal_count=len(self.completed),
                    censored_s=[age*self.dt for age in self.ages], exposure_env_s=self.count*horizon)


def compare_frozen(baseline, current):
    """Prospective paired engineering + one-sided sign-test resource stop, no AC PASS."""
    import statistics
    required = ('seed', 'sampling', 'initial_state', 'layout', 'normalization', 'contract')
    for report in (baseline, current):
        if any(key not in report['protocol'] for key in required):
            raise ValueError('Missing comparison provenance')
        n, horizon = report['count'], report['steps']*report['dt']
        first, tails = report['first'], report['censored_s']
        if (n != 64 or len(first) != n or len(tails) != n or
                [row['env'] for row in first] != list(range(n)) or
                not math.isclose(report['exposure_env_s'], n*horizon) or
                any(not math.isfinite(x) or not 0 <= x <= horizon for x in tails) or
                any(not math.isfinite(row['duration_s']) or not 0 < row['duration_s'] <= horizon for row in first)):
            raise ValueError('Invalid population, exposure or censoring')
        totals = [tails[i]+sum(row['duration_s'] for row in report['completed'] if row['env'] == i) for i in range(n)]
        if report['terminal_count'] != len(report['completed']) or any(not math.isclose(x, horizon) for x in totals):
            raise ValueError('Missing terminals or invalid exposure accounting')
    if (baseline['protocol'] != current['protocol'] or baseline['protocol']['sampling'] != 'mean' or
            any(baseline[k] != current[k] for k in ('count', 'steps', 'dt', 'exposure_env_s'))):
        raise ValueError('Incomparable frozen policy populations')
    before, after = baseline['first'], current['first']
    worse = sum(b['duration_s']-a['duration_s'] >= .25-1e-9 for b, a in zip(before, after))
    better = sum(a['duration_s']-b['duration_s'] >= .25-1e-9 for b, a in zip(before, after))
    pairs = worse+better
    p = sum(math.comb(pairs, k) for k in range(worse, pairs+1))/2**pairs
    median_before = statistics.median(r['duration_s'] for r in before)
    median_after = statistics.median(r['duration_s'] for r in after)
    survival_loss = sum(r['survived'] for r in before)-sum(r['survived'] for r in after)
    early = lambda rows: sum(r['native_failure'] and r['duration_s'] <= .5 for r in rows)
    early_increase = early(after)-early(before)
    engineering = median_after < .75*median_before or survival_loss >= 8 or early_increase >= 8
    return dict(stop=bool(engineering and worse >= 16 and p <= .01),
                paired_worse=worse, paired_better=better, sign_test_p=p,
                median_before_s=median_before, median_after_s=median_after,
                survival_loss_count=survival_loss, early_native_increase_count=early_increase,
                scope='training-seed resource decision; no heldout/task acceptance')


def frozen_balance(wrapped, runner, audit, seed, contract):
    """Disposable evaluation process; model, Adam and normalizers must stay byte exact."""
    import copy
    import hashlib
    import json
    import torch
    from .resume import tensor_error, rng_state, restore_rng
    env = wrapped.unwrapped
    saved_rng = rng_state()
    try:
        env.green_phase = 'frozen-mean'
        env.seed(seed)
        obs, _ = wrapped.reset()
        initial = audit.snapshot()
        digest = lambda value: hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
        physical = {k: initial[k].tolist() for k in ('root_state_w', 'joint_pos', 'joint_vel')}
        protocol = dict(seed=seed, sampling='mean', initial_state=digest(physical),
                        layout=digest(env.scene.env_origins.cpu().tolist()),
                        normalization='frozen checkpoint stats', contract=contract)
        policy = runner.get_inference_policy(device=env.device)
        before = copy.deepcopy(runner.alg.save())
        data = EpisodeExposure(env.num_envs, env.max_episode_length, env.step_dt)
        with torch.inference_mode():
            for _ in range(env.max_episode_length):
                obs, _, done, extra = wrapped.step(policy(obs, stochastic_output=False))
                data.record(done.bool().cpu().tolist(), env.green_last_fall.cpu().tolist(),
                            env.green_last_native_failure.cpu().tolist(),
                            extra.get('time_outs', torch.zeros_like(done)).bool().cpu().tolist())
        assert tensor_error(before, runner.alg.save()) == 0., 'Evaluation changed algorithm/normalizers'
        result = data.finish(protocol)
        result['frozen_algorithm_max_error'] = 0.
        return result
    finally:
        restore_rng(saved_rng)
