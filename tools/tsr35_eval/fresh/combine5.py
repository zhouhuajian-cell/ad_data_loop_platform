import numpy as np,json
from pathlib import Path
from guard5 import CH,CODES
def consensus(sc,ids):
 ix=CODES.index(CH)
 if len(ids)<3:return False
 p=sc['probe'][ids,ix];whole=sc['whole'][ids,ix]
 heads=np.stack([sc[k+str(n)][ids,ix] for k in ['control','real','extended'] for n in (1501,1502,1503)])
 return bool(p.min()>.50 and whole.mean()>.75 and whole.max()>.85 and heads.mean(0).max()>.5)
def refinement(root):
 import collections
 d=Path(root)
 groups=collections.defaultdict(list)
 if not (d/'refine.local').exists():return set()
 data=json.load(open(d/'refine.local'))
 for j,row in enumerate(data):groups[(row[0],row[1])].append(j)
 sc=dict(np.load(d/'outline.npz'))
 return {k for k,ids in groups.items() if sum(data[j][-1] for j in ids)>=2 or consensus(sc,ids)}
