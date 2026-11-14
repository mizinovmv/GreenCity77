"""Sealed policy port is a pure bounded MLP, not an env/native capability."""
import unittest


class ScopeTests(unittest.TestCase):
    def test_controller_rejects_hooks_capabilities_mutation_and_unbounded_targets(self):
        try:
            import torch
        except ImportError:
            self.skipTest('Pinned torch runtime required')
        from green_task.scope import SealedMLPPort
        model = torch.nn.Sequential(torch.nn.Linear(2, 1))
        with torch.no_grad():
            model[0].weight.zero_()
            model[0].bias.zero_()
        port = SealedMLPPort(model, torch.tensor([-1.]), torch.tensor([1.]))
        self.assertEqual(port.targets(torch.zeros((1, 2))).item(), 0.)
        model.native_handle = object()
        with self.assertRaises(AssertionError):
            port.targets(torch.zeros((1, 2)))
        del model.native_handle
        hook = model.register_forward_hook(lambda *args: None)
        with self.assertRaises(AssertionError):
            port.targets(torch.zeros((1, 2)))
        hook.remove()
        with torch.no_grad():
            model[0].bias.fill_(2.)
        with self.assertRaises(AssertionError):
            port.targets(torch.zeros((1, 2)))

        unsafe = SealedMLPPort(model, torch.tensor([-1.]), torch.tensor([1.]))
        with self.assertRaises(AssertionError):
            unsafe.targets(torch.zeros((1, 2)))
