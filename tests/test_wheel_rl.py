"""Behavioral contracts; run with the pinned runtime's torch, without Kit."""
import math
import unittest
try:
    import torch
except ImportError:
    torch = None
if torch is not None:
    from green_wheels.learning import periodic_positions, reward_terms, command_ranges, feasible_leader_limits
from green_diagnostic.evidence import compare_neighbors
import numpy as np


@unittest.skipUnless(torch is not None, 'requires torch in the pinned mlrig runtime')
class WheelLearningTests(unittest.TestCase):
    def test_continuous_angles_have_no_pi_jump_or_turn_count(self):
        q = torch.tensor([[.3, math.pi - 1e-5], [.3, -math.pi + 1e-5]], dtype=torch.float64)
        observed = periodic_positions(q, [1])
        self.assertTrue(torch.allclose(observed[0], observed[1], atol=3e-5))
        self.assertTrue(torch.allclose(observed, periodic_positions(q + torch.tensor([0., 8*math.pi]), [1]), atol=1e-6))

    def test_reset_preserves_neighbor_memory(self):
        before = {name: np.array([[1., 2.], [3., 4.]]) for name in
                  ('state', 'actions', 'command', 'reward_sum', 'age', 'command_time')}
        before['clock'] = np.array(123)
        after = {name: value.copy() for name, value in before.items()}
        after['actions'][0] = 0.
        self.assertTrue(compare_neighbors(before, after, 0)['pass'])
        for name in before:
            corrupted = {key: value.copy() for key, value in after.items()}
            if corrupted[name].ndim:
                corrupted[name][1] = 0.
            else:
                corrupted[name] += 1
            self.assertFalse(compare_neighbors(before, corrupted, 0)['pass'], name)

    def test_fall_and_airborne_cannot_earn_tracking_reward(self):
        args = dict(vx=torch.tensor([.5, .5, .5]), yaw=torch.zeros(3), command=torch.tensor([[.5, 0.]]*3),
                    gravity_z=torch.tensor([-1., 0., -1.]), height=torch.tensor([1.28, .9, 1.28]),
                    loaded=torch.tensor([True, True, False]))
        terms = reward_terms(**args)
        self.assertGreater(float(terms['track'][0]), .99)
        self.assertEqual(float(terms['track'][1]), 0.)
        self.assertEqual(float(terms['track'][2]), 0.)
        self.assertLess(float(terms['survive'][1]), 0.)

    def test_wrong_direction_and_yaw_reduce_reward(self):
        args = dict(vx=torch.tensor([.5, -.5, .5]), yaw=torch.tensor([.2, .2, -1.]),
                    command=torch.tensor([[.5, .2]]*3), gravity_z=-torch.ones(3),
                    height=torch.full((3,), 1.28), loaded=torch.ones(3, dtype=torch.bool))
        terms = reward_terms(**args)
        self.assertGreater(float(terms['track'][0]), float(terms['track'][1]))
        self.assertGreater(float(terms['yaw'][0]), float(terms['yaw'][2]))

    def test_curriculum_does_not_silently_expand(self):
        self.assertEqual(command_ranges('stand'), ((0., 0.), (0., 0.)))
        self.assertEqual(command_ranges('translate')[1], (0., 0.))
        with self.assertRaises(ValueError):
            command_ranges('automatic')

    def test_targets_respect_follower_limits_and_negative_gearing(self):
        import xml.etree.ElementTree as ET
        source = ET.fromstring('''<robot>
          <joint name="leader" type="revolute"><limit lower="-1" upper="1"/></joint>
          <joint name="follower" type="revolute"><limit lower="-.5" upper=".5"/>
            <mimic joint="leader" multiplier="-2" offset=".1"/></joint></robot>''')
        lower, upper = feasible_leader_limits(source, ['leader'])['leader']
        self.assertAlmostEqual(lower, -.2)
        self.assertAlmostEqual(upper, .3)
        source[1].find('mimic').set('offset', '10')
        with self.assertRaises(ValueError):
            feasible_leader_limits(source, ['leader'])

    def test_native_failures_latch_and_reset_only_selected_environment(self):
        from green_wheels.failures import SubstepFailures
        f = SubstepFailures(2, 'cpu')
        q = torch.zeros((2, 2)); dq = q.clone(); limits = torch.full_like(q, 6.)
        dq[0, 1] = 9.103796
        self.assertEqual(f.observe(q, dq, limits, []).tolist(), [True, False])
        dq.zero_()
        self.assertEqual(f.observe(q, dq, limits, []).tolist(), [False, False])
        self.assertEqual(f.failed.tolist(), [True, False])
        self.assertEqual(f.timeouts(torch.ones(2, dtype=torch.bool)).tolist(), [False, True])
        q[1] = torch.tensor([.1, -.2])
        self.assertEqual(f.observe(q, dq, limits, [(1, 0, -2., 0.)]).tolist(), [False, False])
        q[1, 1] = -.149
        self.assertEqual(f.observe(q, dq, limits, [(1, 0, -2., 0.)]).tolist(), [False, True])
        before = f.snapshot()
        f.reset(torch.tensor([0]))
        after = f.snapshot()
        self.assertTrue(compare_neighbors(before, after, 0)['pass'])
        after['failure_mimic'][1] = 0
        self.assertFalse(compare_neighbors(before, after, 0)['pass'])
        self.assertEqual(f.failed.tolist(), [False, True])
        q[0, 0] = float('nan')
        with self.assertRaises(RuntimeError):
            f.observe(q, dq, limits, [])

    def test_checkpoint_requires_same_termination_and_reward_contract(self):
        from green_wheels.resume import validate_contract
        contract = dict(version=2, stage='stand', control_dt=.01)
        validate_contract({'training_contract': contract}, contract)
        for old in ({}, {'training_contract': dict(contract, version=1)},
                    {'training_contract': dict(contract, control_dt=.02)},
                    {'training_contract': dict(contract, stage='turn')}):
            with self.assertRaises(ValueError):
                validate_contract(old, contract)

    def test_replay_rejects_nonfinite_optimizer_state(self):
        from green_wheels.resume import tensor_error
        for bad in (float('nan'), float('inf')):
            state = {'first': torch.zeros(1), 'optimizer': torch.tensor([bad])}
            with self.assertRaises(AssertionError):
                tensor_error(state, state)

@unittest.skipUnless(torch is not None, 'requires torch in the pinned mlrig runtime')
class TrainingMeasurementTests(unittest.TestCase):
    def test_sparse_trace_keeps_all_evaluation_and_terminal_transitions(self):
        from green_wheels.training_metrics import retain_trace
        self.assertFalse(retain_trace(1, 32, 'train'))
        self.assertTrue(retain_trace(32, 32, 'train'))
        self.assertTrue(retain_trace(1, 32, 'after-pilot'))
        self.assertTrue(retain_trace(1, 32, 'train', terminal=True))
        with self.assertRaises(ValueError):
            retain_trace(1, 0, 'train')

    def test_gradient_summary_rejects_nan_and_records_real_gradient(self):
        from green_wheels.training_metrics import gradient_summary
        parameter = torch.nn.Parameter(torch.tensor([3., 4.]))
        (parameter.square().sum()/2).backward()
        self.assertAlmostEqual(gradient_summary([parameter])['norm'], 5.)
        parameter.grad[0] = float('nan')
        with self.assertRaises(RuntimeError):
            gradient_summary([parameter])

@unittest.skipUnless(torch is not None, 'requires torch in the pinned mlrig runtime')
class ContactMappingTests(unittest.TestCase):
    def test_large_batch_contact_mapping_rejects_a_real_sensor_offset(self):
        from green_wheels.learning import contact_mapping
        # Thirty-two widely spaced environments, permuted sensor order.
        positions = torch.tensor([[i*25.+.12345, .18923, .18295] for i in range(32)])
        sensors = positions.flip(0).clone()
        sensors[:, 2] += 5e-6
        self.assertEqual(contact_mapping(positions, sensors).tolist(), list(reversed(range(32))))
        sensors[10, 2] += .001
        with self.assertRaises(AssertionError):
            contact_mapping(positions, sensors)


if __name__ == '__main__':
    unittest.main()
