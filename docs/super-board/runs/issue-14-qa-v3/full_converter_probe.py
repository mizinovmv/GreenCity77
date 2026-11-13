"""Inject one actual USD constraint corruption after real import, before product audit.
Usage: full_converter_probe.py CONVERTER URDF NEW_OUTPUT fixed|revolute
No source assets or shared runtime files are modified.
"""
import importlib.util
import json
from pathlib import Path
import sys

converter, source, output, kind = sys.argv[1:]
spec = importlib.util.spec_from_file_location('converter', converter)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
audit = m.audit_usd

def corrupt_then_audit(robot, usd, source_dir):
    from pxr import Usd, UsdPhysics
    schema = {'fixed': UsdPhysics.FixedJoint, 'revolute': UsdPhysics.RevoluteJoint}[kind]
    stage = Usd.Stage.Open(usd)
    prim = next(p for p in stage.Traverse() if p.IsA(schema))
    path = prim.GetPath()
    assert UsdPhysics.Joint(prim).GetJointEnabledAttr().Get() is True
    assert UsdPhysics.Joint(prim).GetJointEnabledAttr().Set(False)
    stage.GetRootLayer().Save()
    stage = None
    reopened = Usd.Stage.Open(usd)
    prim = reopened.GetPrimAtPath(path)
    assert prim.IsA(schema)
    assert UsdPhysics.Joint(prim).GetJointEnabledAttr().Get() is False
    witness = dict(kind=kind, joint=str(path), enabled=False, usd=usd)
    Path(output).with_suffix('.witness.json').write_text(json.dumps(witness, indent=2) + '\n')
    print('INDEPENDENT_DISABLED_JOINT', json.dumps(witness), flush=True)
    reopened = None
    return audit(robot, usd, source_dir)

m.audit_usd = corrupt_then_audit
sys.argv = [str(Path(m.__file__)), source, output]
m.main()
