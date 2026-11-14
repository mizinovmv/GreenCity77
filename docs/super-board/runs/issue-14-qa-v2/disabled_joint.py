import importlib.util
import sys
from pathlib import Path
spec = importlib.util.spec_from_file_location('converter', '/home/mmv/isaac_lab_arena/issue14/qa-v2/import_green_robot.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
audit = m.audit_usd
def corrupt_then_audit(robot, usd, source_dir):
    from pxr import Usd, UsdPhysics
    stage = Usd.Stage.Open(usd)
    prim = next(p for p in stage.Traverse() if p.GetName() == 'left_thumb_intermediate_joint' and p.IsA(UsdPhysics.Joint))
    assert UsdPhysics.Joint(prim).GetJointEnabledAttr().Set(False)
    stage.GetRootLayer().Save()
    stage = None
    return audit(robot, usd, source_dir)
m.audit_usd = corrupt_then_audit
sys.argv = [str(Path(m.__file__)), *sys.argv[1:]]
m.main()
