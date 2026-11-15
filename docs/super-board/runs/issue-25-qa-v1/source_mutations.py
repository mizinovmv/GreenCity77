import io,sys,unittest
from pathlib import Path
import green_diagnostic.evidence as module
source=Path('green_diagnostic/evidence.py').read_text()
for name,old,new in [('neighbor always-pass','all(v == 0 for v in errors.values())','True'),('touching allowed','(gap > 0).all()','(gap >= 0).all()')]:
 exec(compile(source.replace(old,new),'<in-memory mutant>','exec'),module.__dict__)
 sys.modules.pop('test_green_diagnostic',None)
 result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.discover('tests',pattern='test_green_diagnostic.py'))
 assert len(result.failures)==1 and not result.errors,name+' unexpected result'
 print('EXPECTED RED:',name)
 exec(compile(source,'<restored>','exec'),module.__dict__)
