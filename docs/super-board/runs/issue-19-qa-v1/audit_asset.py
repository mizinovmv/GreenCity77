import json,math,pathlib,hashlib
from pxr import Usd,UsdPhysics
root=pathlib.Path('/home/mmv/isaac_lab_arena/issue19/qa-v1-e2a63cb-mallet')
p=root/'output'
params=json.load((p/'parameters.json').open())
masses=json.load((p/'native-masses.json').open())
stage=Usd.Stage.Open('/home/mmv/isaac_lab_arena/issue14/audited-v6/green_arena/green_arena.usda')
expected={prim.GetName():prim.GetAttribute('physics:mass').Get() for prim in stage.Traverse() if prim.HasAPI(UsdPhysics.RigidBodyAPI)}
names=params['native_maps']['robot']['bodies']
errors=[]
for i,name in enumerate(names):
 for row in masses['robot']:
  if not math.isclose(row[i],expected[name],rel_tol=1e-5,abs_tol=1e-8):errors.append((name,row[i],expected[name]))
assert not errors, errors
# Original conversion report checks every input mesh/URDF and every generated output, independently of probe assertions.
base=pathlib.Path('/home/mmv/isaac_lab_arena/issue14/audited-v6')
conversion=json.load((base/'conversion.json').open())
for path,digest in conversion['input_sha256'].items():assert hashlib.file_digest(open(path,'rb'),'sha256').hexdigest()==digest,path
for path,digest in conversion['output_sha256'].items():assert hashlib.file_digest(open(base/path,'rb'),'sha256').hexdigest()==digest,path
print(json.dumps(dict(robot_masses_matched=len(names),environments=len(masses['robot']),input_files_matched=len(conversion['input_sha256']),output_files_matched=len(conversion['output_sha256'])),indent=2))
