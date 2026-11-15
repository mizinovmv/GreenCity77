import numpy as np
from green_diagnostic.run import guard_root
from green_diagnostic.evidence import compare_neighbors,separated_envelopes,batch_result
class Robot:
 def write_root_pose_to_sim_index(self,*a,**k):return 'original'
 def write_root_velocity_to_sim(self,*a,**k):return 'original'
r=Robot(); originals=guard_root(r)
for name in originals:
 try:getattr(r,name)();raise AssertionError('unguarded root write')
 except RuntimeError:pass
for name,method in originals.items():setattr(r,name,method);assert getattr(r,name)()=='original'
for n in (2,100):
 b={'pose':np.zeros((n,7)),'clock':np.array(9),'action':np.ones((n,41))}
 a={k:v.copy() for k,v in b.items()};a['pose'][0,0]=1
 assert compare_neighbors(b,a,0)['pass']
 a['pose'][-1,0]=np.nan;assert not compare_neighbors(b,a,0)['pass']
 a={k:v.copy() for k,v in b.items()};a['action'][-1,1]=2;assert not compare_neighbors(b,a,0)['pass']
assert not separated_envelopes([[2,0,0]],[[1,1,1]])
assert not separated_envelopes([[0,0,0],[1,0,0]],[[1,1,1],[2,1,1]])
assert batch_result([{'walking_success':False}]*100,100)['successes']==0
try:batch_result([{'walking_success':True}]*99,100);raise AssertionError('missing row accepted')
except ValueError:pass
print('Review adversarial boundary/write/reset/metrics assertions PASS; 0 simulator claims')
