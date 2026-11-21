"""Host wall-time attribution, including native waits; not GPU kernel durations."""
from contextlib import contextmanager
from time import perf_counter


class StepProfile:
    def __init__(self, clock=perf_counter):
        self.clock = clock
        self.started = None
        self.seconds = dict.fromkeys(('physics', 'kit_render', 'wbc', 'sensors',
                                     'trace', 'isolation', 'actuators'), 0.)
        self.stack = []
        self.originals = []

    def start(self):
        self.started = self.clock()

    @contextmanager
    def section(self, name):
        if self.started is None:
            yield
            return
        frame = [self.clock(), 0.]
        self.stack.append(frame)
        try:
            yield
        finally:
            elapsed = self.clock() - frame[0]
            self.stack.pop()
            self.seconds[name] += elapsed - frame[1]
            if self.stack:
                self.stack[-1][1] += elapsed

    def wrap(self, obj, name, category):
        original = getattr(obj, name)
        def measured(*args, **kwargs):
            with self.section(category):
                return original(*args, **kwargs)
        self.originals.append((obj, name, original))
        setattr(obj, name, measured)

    def finish(self, controls, dt):
        if self.started is None:
            return None
        elapsed = self.clock() - self.started
        self.started = None
        return {'controls': controls, 'simulation_seconds': controls * dt,
                'wall_seconds': elapsed, 'real_time_factor': controls * dt / elapsed,
                'seconds': {**self.seconds, 'other': elapsed - sum(self.seconds.values())},
                'timing': 'exclusive host wall time, native waits included; no per-stage CUDA synchronization'}

    def close(self):
        for obj, name, original in reversed(self.originals):
            setattr(obj, name, original)
        self.originals.clear()


def attach(profile, env, policy, audit):
    profile.wrap(audit, 'original_step', 'physics')
    profile.wrap(env.sim, 'step', 'isolation')
    profile.wrap(env.sim, 'render', 'kit_render')
    profile.wrap(env.scene, 'write_data_to_sim', 'actuators')
    profile.wrap(policy, 'action', 'wbc')
    for sensor in env.scene.sensors.values():
        profile.wrap(sensor, 'update', 'sensors')
        profile.wrap(sensor, '_update_outdated_buffers', 'sensors')
