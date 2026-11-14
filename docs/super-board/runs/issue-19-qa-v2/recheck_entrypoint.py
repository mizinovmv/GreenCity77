"""Independent R1 witness: evaluate real rollout expressions without running Kit."""
import ast
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import sys
import torch
from green_probe.ik import SealedIKPort
from green_probe.profiling import ProfiledCertificate, controller_entrypoints, measured, step_with_targets
from green_task.scope import ClosedScopeCertificate, OwnedJointDriver

source = Path(sys.argv[1])
port = SealedIKPort(torch.full((7,), -2.), torch.full((7,), 2.), torch.zeros(7), range(7))
cert = object.__new__(ProfiledCertificate)
cert.port, cert.errors = port, []
cert.expected = {'inventory': {'controller_entrypoints': controller_entrypoints(port)}}
env = SimpleNamespace(step=Mock())
driver = object.__new__(OwnedJointDriver)
driver.env, driver.port, driver.certificate = env, port, cert
calls = []
def replacement(*args):
    calls.append('replacement')
    return torch.zeros((2, 7))
expressions = []
for node in ast.walk(ast.parse(source.read_text())):
    if isinstance(node, ast.Call):
        if ast.unparse(node.func) == 'port.targets' or (ast.unparse(node.func) == 'measured' and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == 'driver.step'):
            expressions.append(node)
assert expressions
scope = dict(port=port, driver=driver, observation=torch.zeros((2, 72)), measured=measured, step_with_targets=step_with_targets)
rejected = False
with patch.object(ClosedScopeCertificate, 'valid', return_value=True), patch.object(type(port), 'targets', replacement):
    try:
        for node in sorted(expressions, key=lambda n:n.lineno):
            eval(compile(ast.Expression(node), str(source), 'eval'), scope)
    except AssertionError as error:
        assert str(error) == 'Uncertified execution boundary', repr(error)
        rejected = True
result = dict(source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), lines=[n.lineno for n in sorted(expressions,key=lambda n:n.lineno)], replacement_calls=len(calls), env_steps=env.step.call_count, rejected=rejected, physics_run=False)
print(json.dumps(result))
assert rejected and not calls and not env.step.call_count, result
