"""Candidate entrypoint regression: reject a replacement before executing it."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from green_probe.profiling import ProfiledCertificate, controller_entrypoints, measured, step_with_targets
from green_task.scope import ClosedScopeCertificate, OwnedJointDriver
from green_probe.ik import SealedIKPort
import torch


class ScopeTests(unittest.TestCase):
    def test_actual_rollout_rejects_replacement_without_running_it_or_stepping(self):
        port = SealedIKPort(torch.full((7,),-2.),torch.full((7,),2.),torch.zeros(7),range(7))
        certificate = object.__new__(ProfiledCertificate)
        certificate.port, certificate.errors = port, []
        certificate.expected = {'inventory': {'controller_entrypoints': controller_entrypoints(port)}}
        env = SimpleNamespace(step=Mock())
        driver = object.__new__(OwnedJointDriver)
        driver.env, driver.port, driver.certificate = env, port, certificate
        calls = []
        def replacement(*_):
            calls.append('unreviewed')
            return torch.zeros((2, 7))
        source = Path(__file__).resolve().parents[1] / 'scripts/probe_green_contact.py'
        expressions = []
        for node in ast.walk(ast.parse(source.read_text())):
            if not isinstance(node, ast.Call):
                continue
            direct = ast.unparse(node.func) == 'port.targets'
            driver_call = (ast.unparse(node.func) == 'measured' and node.args
                           and isinstance(node.args[0], ast.Constant) and node.args[0].value == 'driver.step')
            if direct or driver_call:
                expressions.append(node)
        self.assertTrue(expressions, 'The production rollout call must be exercised')
        namespace = dict(port=port, driver=driver, observation=torch.zeros((2, 72)),
                         measured=measured, step_with_targets=step_with_targets)
        with patch.object(ClosedScopeCertificate, 'valid', return_value=True):
            with patch.object(type(port), 'targets', replacement):
                with self.assertRaisesRegex(AssertionError, 'Uncertified execution boundary'):
                    for node in sorted(expressions, key=lambda item: item.lineno):
                        eval(compile(ast.Expression(node), str(source), 'eval'), namespace)
        self.assertEqual(calls, [])
        env.step.assert_not_called()

    def test_checked_step_returns_actual_processed_targets_from_one_evaluation(self):
        targets = torch.tensor([[.3, -.4], [.5, -.2]])
        term = SimpleNamespace(_scale=torch.tensor([2., 3.]), _offset=torch.tensor([.1, -.1]),
                               processed_actions=torch.zeros_like(targets))
        def native_step(actions):
            term.processed_actions = actions * term._scale + term._offset
            return 'native result'
        env = SimpleNamespace(step=Mock(side_effect=native_step))
        driver = object.__new__(OwnedJointDriver)
        driver.env, driver.term = env, term
        driver.port = SimpleNamespace(targets=Mock(return_value=targets))
        driver.certificate = SimpleNamespace(valid=Mock(return_value=True))
        result, previous = step_with_targets(driver, torch.zeros((2, 1)))
        self.assertEqual(result, 'native result')
        driver.port.targets.assert_called_once()
        env.step.assert_called_once()
        torch.testing.assert_close(previous, targets)
        term.processed_actions.zero_()
        torch.testing.assert_close(previous, targets)

    def test_unknown_controller_callable_is_rejected_before_it_can_run(self):
        port = SealedIKPort(torch.full((7,),-2.),torch.full((7,),2.),torch.zeros(7),range(7))
        certificate = object.__new__(ProfiledCertificate)
        certificate.port,certificate.errors = port,[]
        certificate.expected = {'inventory':{'controller_entrypoints':controller_entrypoints(port)}}
        def forbidden(*_):
            raise RuntimeError('must never execute')
        with patch.object(ClosedScopeCertificate,'valid',return_value=True):
            self.assertTrue(certificate.valid(None))
            with patch.object(type(port),'targets',forbidden):
                self.assertFalse(certificate.valid(None))
            self.assertTrue(certificate.valid(None))
            function = type(port).targets
            forged = forbidden.__code__.replace(co_filename=function.__code__.co_filename,
                co_firstlineno=function.__code__.co_firstlineno)
            original_code = function.__code__
            try:
                function.__code__ = forged
                self.assertFalse(certificate.valid(None))
            finally:
                function.__code__ = original_code
            self.assertTrue(certificate.valid(None))
            port.fingerprint = forbidden
            self.assertFalse(certificate.valid(None))
