import hashlib,json,sys
from pathlib import Path
root=Path(sys.argv[1]); digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
results={}
for name in ('fresh','disabled-joint'):
 out=root/name; report=out/'conversion.json'; data=json.loads(report.read_text())
 assert digest(report)==(out/'audit.pass').read_text().strip()
 assert all(digest(Path(p))==h for p,h in data['input_sha256'].items())
 assert all(digest(out/p)==h for p,h in data['output_sha256'].items())
 assert data['script_sha256']==digest(root/'import_green_robot.py')
 results[name]=dict(exit=int((root/(name+'.exit')).read_text()), report_sha256=digest(report),usd_sha256=digest(Path(data['usd'])),script_sha256=data['script_sha256'],packages=data['packages'],importer=data['importer_version'],options=data['options'],input_hashes_verified=True,output_hashes_verified=True,audit_status=data['audit']['status'])
assert int((root/'failure.exit').read_text())==1
assert not (root/'failure/conversion.json').exists() and not (root/'failure/audit.pass').exists()
results['mass_failure']=dict(exit=1,report_exists=False,sentinel_exists=False)
results['job_exit']={p.stem:int(p.read_text()) for p in root.glob('*.exit')}
print(json.dumps(results,indent=2))
