"""Speed-reference controller behavior, independent of Kit/PhysX."""
import unittest
try:
    import torch
except ImportError:
    torch = None


@unittest.skipUnless(torch is not None, 'requires pinned mlrig torch')
class WheelVelocityTests(unittest.TestCase):
    def test_signed_tracking_and_reference_bound(self):
        from green_wheels.velocity import speed_reference, velocity_effort
        raw = torch.tensor([-.1, .1, -9., 9.])
        ref = speed_reference(raw)
        self.assertTrue(torch.equal(ref, torch.tensor([-2., 2., -20., 20.])))
        torque = velocity_effort(ref, torch.zeros(4))
        self.assertTrue(torch.allclose(torque, torch.tensor([-1.296, 1.296, -12.96, 12.96])))

    def test_stop_reversal_overspeed_and_no_windup(self):
        from green_wheels.velocity import velocity_effort
        ref = torch.tensor([0., -2., 0., 0.])
        speed = torch.tensor([8., 2., 21., -21.])
        self.assertTrue(torch.allclose(velocity_effort(ref, speed),
                                      torch.tensor([-5.184, -2.592, -13.608, 13.608])))
        for _ in range(100):
            velocity_effort(torch.tensor([20.]), torch.tensor([-20.]))
        self.assertEqual(float(velocity_effort(torch.zeros(1), torch.zeros(1))), 0.)

    def test_nonfinite_and_out_of_contract_rejected(self):
        from green_wheels.velocity import velocity_effort, speed_reference
        for bad in (float('nan'), float('inf'), -float('inf')):
            with self.assertRaises(ValueError):
                speed_reference(torch.tensor([bad]))
            for a, b in ((bad, 0.), (0., bad)):
                with self.assertRaises(ValueError):
                    velocity_effort(torch.tensor([a]), torch.tensor([b]))
        with self.assertRaises(ValueError):
            velocity_effort(torch.tensor([20.01]), torch.zeros(1))

    def test_old_policy_and_changed_servo_contract_rejected_both_directions(self):
        from green_wheels.velocity import training_contract
        from green_wheels.resume import validate_contract, transfer_actor
        old = training_contract(2, 'stand', .01, 'torque')
        new = training_contract(2, 'stand', .01, 'velocity-v1')
        validate_contract({'training_contract': old}, old)
        validate_contract({'training_contract': new}, new)
        for source, target in ((old, new), (new, old), ({}, new)):
            with self.assertRaises(ValueError):
                validate_contract({'training_contract': source}, target)
        changed = dict(new, wheel_control=dict(new['wheel_control'], gain_nm_s_rad=1.))
        with self.assertRaises(ValueError):
            validate_contract({'training_contract': changed}, new)
        with self.assertRaises(ValueError):
            transfer_actor(None, {'infos': {'training_contract': old}}, new, {})

    def test_incompatible_checkpoint_never_enters_rsl_load(self):
        import tempfile
        from pathlib import Path
        from green_wheels.resume import load_compatible
        from green_wheels.velocity import training_contract
        class RslBoundary:
            loaded = False
            def load(self, path):
                self.loaded = True
                return torch.load(path, weights_only=False)['infos']
        runner = RslBoundary()
        new = training_contract(2, 'stand', .01, 'velocity-v1')
        old = training_contract(2, 'stand', .01, 'torque')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'checkpoint.pt'
            torch.save({'infos': {'training_contract': old}}, path)
            with self.assertRaises(ValueError):
                load_compatible(runner, path, new)
            self.assertFalse(runner.loaded)
            torch.save({'infos': {'training_contract': new}}, path)
            self.assertEqual(load_compatible(runner, path, new)['training_contract'], new)
            self.assertTrue(runner.loaded)
