"""Numerical controller seam; synthetic observations are never physical evidence."""
import unittest
import torch
from green_probe.controller import make_controller


class ControllerTests(unittest.TestCase):
    def test_bounded_targets_and_no_environment_capability(self):
        port = make_controller(['left_shoulder_pitch_joint', 'left_index_joint'],
                               torch.tensor([-2., 0.]), torch.tensor([1., 1.5]),
                               torch.tensor([0., 0.]))
        self.assertTrue(torch.allclose(port.targets(torch.tensor([[1., 0., 0.]])), torch.tensor([[0., 0.]])))
        self.assertTrue(torch.allclose(port.targets(torch.tensor([[0., 1., 0.]])), torch.tensor([[-.55, .5]])))
        self.assertTrue(torch.allclose(port.targets(torch.tensor([[0., 0., 1.]])), torch.tensor([[-1.1, 0.]])))
        with self.assertRaises(AssertionError):
            port.targets(torch.tensor([[0., 9., 0.]]))
        with self.assertRaises(AssertionError):
            port.targets(torch.tensor([[float('nan'), 0., 0.]]))
