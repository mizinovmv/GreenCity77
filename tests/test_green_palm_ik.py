"""Pure numerical world-frame contract; these tests are not simulator evidence."""
import unittest
import torch
from green_probe.ik import SealedIKPort


class IKTests(unittest.TestCase):
    def test_slew_limit_preserves_the_resolved_ik_direction(self):
        port = SealedIKPort(torch.full((7,),-2.),torch.full((7,),2.),torch.zeros(7),range(7))
        J = torch.zeros(6,7)
        J[:,:6] = torch.eye(6)
        current = torch.tensor([0.,0.,0.,0.,0.,0.,1.])
        goal = current.clone()
        goal[:2] = torch.tensor([.04,.01])
        observation = torch.cat((torch.zeros(14),current,goal,J.flatten(),torch.zeros(2))).unsqueeze(0)
        target = port.targets(observation)
        self.assertAlmostEqual(float(target[0,0]),.005,places=6)
        self.assertAlmostEqual(float(target[0,0]/target[0,1]),4.,places=5)

    def test_rotating_pose_and_jacobian_together_preserves_joint_target(self):
        port = SealedIKPort(torch.full((7,), -2.), torch.full((7,), 2.), torch.zeros(7), range(7))
        J = torch.zeros(6, 7)
        J[:, :6] = torch.eye(6)
        current = torch.tensor([0.,0.,0.,0.,0.,0.,1.])
        goal = current.clone()
        goal[0] = .01
        obs = torch.cat((torch.zeros(14), current, goal, J.flatten(), torch.zeros(2))).unsqueeze(0)
        target = port.targets(obs)
        self.assertGreater(target[0, 0].item(), 0.)
        self.assertLessEqual(target.abs().max().item(), .02)
        R = torch.tensor([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
        rotated_J = torch.cat((R@J[:3], R@J[3:]))
        current[3:] = torch.tensor([0.,0.,2**-.5,2**-.5])
        goal = current.clone()
        goal[1] = .01
        rotated = torch.cat((torch.zeros(14), current, goal, rotated_J.flatten(), torch.zeros(2))).unsqueeze(0)
        self.assertTrue(torch.allclose(target, port.targets(rotated), atol=1e-6))
        drift = obs.clone()
        drift[:,7:14] = .3
        self.assertLessEqual(float((port.targets(drift)-.3).abs().max()), .005001)
        port.upper[0] = 1.
        with self.assertRaises(AssertionError):
            port.targets(obs)

    def test_float_command_bounds_do_not_round_outside_mimic_intersection(self):
        from green_probe.limits import inward_command_bounds
        high = .44554345162511977
        bounds = inward_command_bounds(torch.tensor([[0.,.5]]), ['thumb'], {'thumb': (0.,high)})
        self.assertLessEqual(float(bounds[0,1]), high)
        self.assertLessEqual(float(bounds[0,1]) * .89778, .4)
        self.assertEqual(float(bounds[0,0]), 0.)
