"""Candidate entrypoint regression: reject a replacement before executing it."""
import unittest
from unittest.mock import patch
from green_probe.profiling import ProfiledCertificate, controller_entrypoints
from green_task.scope import ClosedScopeCertificate
from green_probe.ik import SealedIKPort
import torch


class ScopeTests(unittest.TestCase):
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
