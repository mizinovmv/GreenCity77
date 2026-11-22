import copy
import tempfile
import unittest
from pathlib import Path

from green_telemetry import contract as tc


def sample(step):
    return dict(physics_step=step, sim_time_s=step * tc.PHYSICS_DT_S, sample='physics', task_phase='walk', joint_pos=[.1], joint_vel=[2.],
                command=[.2], applied_torque=[3.], torque_saturated=[False], speed_saturated=[False], mechanical_power=[6.],
                contact_force=[100., 0.], imu_gravity=[0., 0., -1.], imu_ang_vel=[0., 0., 0.], base_pos=[0., 0., .9], foot_pos=[0., .1, .05, 0., -.1, .05])


def trace(steps=200, event_at=100):
    recorder = tc.TraceRecorder()
    for step in range(steps):
        recorder.add(sample(step))
        if step == event_at:
            recorder.mark('contact_on')
    meta = dict(episode_id='e1', env_id=0, seed=17, joints=['knee'], unavailable_channels=['imu_linear_acceleration'],
                components=dict(schema=tc.SCHEMA, scene='s', robot='r', controller='c', simulator='sim'),
                parameters=[dict(name='mass', value=80.8, unit='kg', source='URDF', status='measured', method='sum of links', environment='sim'),
                            dict(name='friction', value=.8, unit='1', source='config', status='assumed')])
    return recorder.finish(meta)


class ContractTest(unittest.TestCase):
    def test_recorder_keeps_control_stream_and_real_event_window(self):
        meta, rows = trace()
        self.assertEqual(tc.validate_trace(meta, rows), [])
        steps = {row['physics_step'] for row in rows}
        self.assertTrue(set(range(50, 151)).issubset(steps))
        self.assertTrue({0, 20, 40, 160, 180, 199}.issubset(steps))
        self.assertNotIn(21, steps)

    def test_gap_duplicate_order_and_time_are_refused(self):
        meta, rows = trace()
        self.assertTrue(any('gaps' in e for e in tc.validate_trace(meta, [r for r in rows if r['physics_step'] != 100])))
        self.assertTrue(any('duplicate' in e for e in tc.validate_trace(meta, [*rows[:5], rows[4], *rows[5:]])))
        self.assertTrue(any('out_of_order' in e for e in tc.validate_trace(meta, [rows[1], rows[0], *rows[2:]])))
        broken = copy.deepcopy(rows)
        broken[3]['sim_time_s'] += .0005
        self.assertTrue(any('time_mismatch' in e for e in tc.validate_trace(meta, broken)))

    def test_interpolated_or_extra_samples_are_refused(self):
        meta, rows = trace()
        fake = copy.deepcopy(rows)
        fake[10]['sample'] = 'interpolated'
        self.assertTrue(any('not_a_physics_sample' in e for e in tc.validate_trace(meta, fake)))
        extra = sorted([*rows, sample(21)], key=lambda row: row['physics_step'])
        self.assertTrue(any('unexpected_samples' in e for e in tc.validate_trace(meta, extra)))

    def test_power_must_match_torque_and_speed(self):
        meta, rows = trace()
        broken = copy.deepcopy(rows)
        broken[0]['mechanical_power'] = [99.]
        self.assertTrue(any('power_mismatch' in e for e in tc.validate_trace(meta, broken)))

    def test_missing_fields_and_unsupported_version_are_refused(self):
        meta, rows = trace()
        for field in tc.META_FIELDS:
            partial = {k: v for k, v in meta.items() if k != field}
            self.assertIn(f'meta:missing:{field}', tc.validate_trace(partial, rows))
        for field in tc.RECORD_FIELDS:
            broken = copy.deepcopy(rows)
            del broken[0][field]
            self.assertTrue(tc.validate_trace(meta, broken), field)
        self.assertEqual(tc.validate_trace({**meta, 'schema': 'green-telemetry/2'}, rows), ['meta:unsupported_schema:green-telemetry/2'])

    def test_parameters_need_source_and_measurement_method(self):
        meta, rows = trace()
        bad = copy.deepcopy(meta)
        del bad['parameters'][0]['method']
        self.assertIn('parameter:mass:measurement_without_method', tc.validate_trace(bad, rows))
        bad = copy.deepcopy(meta)
        bad['parameters'][1]['status'] = 'guess'
        self.assertIn('parameter:friction:bad_status', tc.validate_trace(bad, rows))

    def test_applied_torque_cannot_be_declared_unavailable(self):
        meta, rows = trace()
        self.assertIn('meta:applied_torque_unavailable',
                      tc.validate_trace({**meta, 'unavailable_channels': ['applied_torque']}, rows))

    def test_nonconsecutive_physics_is_rejected_while_recording(self):
        recorder = tc.TraceRecorder()
        recorder.add(sample(0))
        with self.assertRaises(ValueError):
            recorder.add(sample(2))

    def test_file_round_trip_reproduces_the_verdict(self):
        meta, rows = trace()
        with tempfile.TemporaryDirectory() as root:
            path = Path(root, 'trace.jsonl.gz')
            tc.write_trace(path, meta, rows)
            loaded_meta, loaded = tc.read_trace(path)
        self.assertEqual((loaded_meta, loaded), (meta, rows))
        self.assertEqual(tc.validate_trace(loaded_meta, loaded), [])

    def test_contact_events_ignore_solver_chatter(self):
        from green_telemetry.run_trace import ContactEvents
        contacts = ContactEvents(feet=1, hold_steps=3)
        seen = [event for force in (30., 0., 30., 0., 30., 30., 30., 30.) for event in contacts.update([force])]
        self.assertEqual(seen, ['contact_on'])
        seen = [event for force in (2., 40., 2., 2., 2.) for event in contacts.update([force])]
        self.assertEqual(seen, ['contact_off'])


    def test_runtime_parameter_tables_satisfy_the_contract(self):
        from green_locomotion.actuator_profile import load_profile
        from green_telemetry.run_trace import actuator_parameters, asset_parameters
        rows = asset_parameters() + actuator_parameters(load_profile('real-v1'))
        self.assertEqual(tc.validate_parameters(rows), [])
        self.assertIn('action_delay', {row['name'] for row in rows})


if __name__ == '__main__':
    unittest.main()
