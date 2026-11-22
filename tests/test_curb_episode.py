import copy
import unittest

from green_city.episode import EPISODE, evaluate_episode
from green_city.street_slice import load_layout, world_center
from green_telemetry import contract as tc

LAYOUT = load_layout()
TOP = LAYOUT['route']['curb_height_m'] + EPISODE['ankle_height_m']
CURB_X = world_center(LAYOUT, [LAYOUT['boxes']['curb'][0], 0., 0.])[0]


def row(step, x, left=None, right=None, force=(300., 300.), y=0.):
    left = (x, .1, .045) if left is None else left
    right = (x, -.1, .045) if right is None else right
    return dict(physics_step=step, sim_time_s=step * tc.PHYSICS_DT_S, sample='physics', task_phase='walk', joint_pos=[0.], joint_vel=[0.],
                command=[0.], applied_torque=[0.], torque_saturated=[False], speed_saturated=[False], mechanical_power=[0.],
                contact_force=list(force), imu_gravity=[0., 0., -1.], imu_ang_vel=[0., 0., 0.], base_pos=[x, y, .9], foot_pos=[*left, *right])


def episode(edit=None, end_x=None, events=()):
    """Walk at 0.8 m/s from the start to the top surface, then stand for two seconds."""
    final = CURB_X + 1. if end_x is None else end_x
    recorder = tc.TraceRecorder()
    step, x = 0, 0.
    while step < 20000:
        x = min(final, step * .0008)
        on_top = x >= CURB_X + .35
        z = TOP if on_top else .045
        sample = row(step, x, (x, .1, z), (x, -.1, z))
        sample = edit(sample) if edit else sample
        recorder.add(sample)
        if step in events:
            recorder.mark(events[step])
        if x >= final and step > final / .0008 + 2200:
            break
        step += 1
    return recorder.finish(dict(episode_id='e', env_id=0, seed=1, joints=['j'], unavailable_channels=[], external_support=False, base_writes_after_init=0,
                                components=dict(schema=tc.SCHEMA, scene='s', robot='r', controller='c', simulator='i'),
                                parameters=[dict(name='mass', value=80., unit='kg', source='sim', status='assumed')]))


class EpisodeTest(unittest.TestCase):
    def test_complete_walk_succeeds_and_replays_identically(self):
        meta, rows = episode()
        first = evaluate_episode(meta, rows, LAYOUT)
        self.assertTrue(first['success'], first)
        self.assertEqual(first['phases'], ['sidewalk', 'curb', 'top', 'hold'])
        self.assertEqual(evaluate_episode(copy.deepcopy(meta), copy.deepcopy(rows), LAYOUT), first)

    def test_fall_timeout_and_short_route_fail(self):
        meta, rows = episode(events={3000: 'fall'})
        self.assertEqual(evaluate_episode(meta, rows, LAYOUT)['reason'], 'fall')
        meta, rows = episode()
        self.assertEqual(evaluate_episode(meta, rows, LAYOUT, {**EPISODE, 'timeout_s': 5.})['reason'], 'timeout')
        self.assertEqual(evaluate_episode(meta, rows, LAYOUT, {**EPISODE, 'min_sidewalk_m': 50.})['reason'], 'route_skipped')

    def test_recorded_fall_without_free_base_metadata(self):
        meta, rows = episode(events={3000: 'fall'})
        del meta['external_support'], meta['base_writes_after_init']
        verdict = evaluate_episode(meta, rows, LAYOUT)
        self.assertFalse(verdict['success'])
        self.assertEqual(verdict['reason'], 'fall')

    def test_one_foot_on_top_is_not_success(self):
        def lower_right(sample):
            sample['foot_pos'][5] = .045
            return sample
        meta, rows = episode(lower_right)
        self.assertEqual(evaluate_episode(meta, rows, LAYOUT)['reason'], 'one_foot_on_top')

    def test_unloaded_feet_do_not_count(self):
        def airborne(sample):
            sample['contact_force'] = [0., 0.]
            return sample
        meta, rows = episode(airborne)
        self.assertEqual(evaluate_episode(meta, rows, LAYOUT)['reason'], 'top_not_reached')

    def test_external_support_or_base_write_fails(self):
        meta, rows = episode()
        self.assertEqual(evaluate_episode({**meta, 'external_support': True}, rows, LAYOUT)['reason'], 'unproven_free_base')
        self.assertEqual(evaluate_episode({**meta, 'base_writes_after_init': 1}, rows, LAYOUT)['reason'], 'unproven_free_base')
        partial = {k: v for k, v in meta.items() if k != 'external_support'}
        self.assertEqual(evaluate_episode(partial, rows, LAYOUT)['reason'], 'unproven_free_base')

    def test_teleport_and_leaving_route_fail(self):
        def jump(sample):
            if sample['physics_step'] >= 4000:
                sample['base_pos'][0] += 1.
            return sample
        meta, rows = episode(jump)
        self.assertEqual(evaluate_episode(meta, rows, LAYOUT)['reason'], 'base_jump')
        def drift(sample):
            sample['base_pos'][1] = sample['physics_step'] * .0005
            return sample
        meta, rows = episode(drift)
        self.assertEqual(evaluate_episode(meta, rows, LAYOUT)['reason'], 'left_route')

    def test_missing_or_stale_observations_fail(self):
        meta, rows = episode()
        self.assertEqual(evaluate_episode(meta, [r for r in rows if r['physics_step'] != 2000], LAYOUT)['reason'], 'invalid_trace')
        broken = copy.deepcopy(rows)
        del broken[5]['foot_pos']
        self.assertEqual(evaluate_episode(meta, broken, LAYOUT)['reason'], 'invalid_trace')


if __name__ == '__main__':
    unittest.main()
