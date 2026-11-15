import json,hashlib,math
from pathlib import Path
import numpy as np
P=Path('/home/mmv/isaac_lab_arena/issue25/runs')
read=lambda p:json.loads(p.read_text())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
r={}
for name in ('reference-final','one-final','two-final','hundred-r2'):
 p=P/name
 assert (p/'exit.status').read_text().strip()=='0'
 assert (p/'launcher.log').exists()
 assert all((p/f).stat().st_size for f in ('run.log','command.txt','start.utc','end.utc','pid','native.pid'))
 r[name]={'command':(p/'command.txt').read_text(),'pids':[(p/f).read_text().strip() for f in ('pid','native.pid')]}
ref=read(P/'reference-final/reference-result.json'); assert ref['build'] and ref['selected_reset'] and not ref['green_success']
assert len(ref['asset_sha256'])==9
for p,d in ref['asset_sha256'].items(): assert sha(Path(p))==d
for n in ('net_normal_contact_samples_N','object_net_normal_contact_samples_N'): assert len(ref[n])==20
r['reference_assets']=9
p=P/'hundred-r2'; result=read(p/'result.json'); n=0; minz=math.inf; maxtilt=0.; maxjump=0.; first=None; previous=None
for line in (p/'trace.jsonl').open():
 row=json.loads(line); pose=np.array(row['root_pose']); vel=np.array(row['root_velocity']); n+=1
 assert pose.shape==(100,7) and vel.shape==(100,6)
 assert np.isfinite(pose).all() and np.isfinite(vel).all()
 q=pose[:,3:]; assert np.max(np.abs(np.linalg.norm(q,axis=1)-1))<1e-5
 tilt=np.arccos(np.clip(1-2*(q[:,0]**2+q[:,1]**2),-1,1))
 minz=min(minz,float(pose[:,2].min())); maxtilt=max(maxtilt,float(tilt.max()))
 assert np.all(pose[:,2]>=.8) and np.all(tilt<=.35)
 assert len(row['outcomes'])==100
 assert np.array_equal(row['episode_counts'],np.repeat(n,100))
 if first is None:first=pose.copy()
 if previous is not None:maxjump=max(maxjump,float(np.linalg.norm(pose[:,:3]-previous[:,:3],axis=1).max()))
 previous=pose
assert n==1145 and maxjump<.02
assert np.all(pose[:,0]-first[:,0]>=10)
assert result['successes']==100 and len(result['outcomes'])==100
r['independent_root_audit']={'controls':n,'min_z':minz,'max_quaternion_tilt':maxtilt,'max_control_jump':maxjump,'dx_range':[(pose[:,0]-first[:,0]).min(),(pose[:,0]-first[:,0]).max()]}
# All envs carry identical physical parameter buffers; limits and inertia are finite.
m=read(p/'native-model.json')
for k,v in m['buffers'].items():
 a=np.array(v);assert a.shape[0]==100 and np.isfinite(a).all(); assert np.array_equal(a,np.repeat(a[:1],100,axis=0)),k
cfg=read(p/'effective-config.json')
r['scene']={'robot':cfg['scene']['robot'],'sim':cfg['sim']}
# Frozen external authorization bundle and dependency hashes remain real files.
prov=read(p/'wbc-provenance.json'); freeze=Path('/home/mmv/isaac_lab_arena/issue5/models/original-green-wbc-20261114')
for f,d in prov['sha256'].items():assert sha(freeze/f)==d
h=read(p/'physics-handoff.json')
for f,d in h['executed_sha256'].items():assert sha(Path(f))==d
r['verified_frozen_files']=len(prov['sha256'])
r['runtime_revisions']=(p/'SOURCE_REVISIONS').read_text()
r['video_sha256']=sha(P/'two-final/video/green-native-hero_0000.mp4')
print(json.dumps(r,indent=2))
