import sys,os
from pathlib import Path
out=Path('final35/v3').resolve()
sys.path.insert(0,str(Path('final35/ready').resolve()))
os.chdir('..')
from proposals import *
from fit import read, match
from tsr_lite_v3 import refine_lite, regional, recover_zone
from collections import Counter
torch.set_num_threads(1)
ms=np.zeros((2,36,36),int)
seen=set()
src=ROOT.parent/'v3-ro-20261226'
paths=load(src/'sources.json')['selected']
for s in ['transfer','cal','stratified','hold','auxiliary','extended','unseen']:
 baseline={sha:{tuple(b):o for b,q,o,k,z in rs if q is not None} for sha,cc,g,rs in read(s)}
 changes=Counter();diff=0
 for r,t,sc,imgs,x in batches(s):
  sha=r['sha'];cc=r['country']
  assert sha not in seen
  seen.add(sha)
  det=[dict(box=b,score=q) for b,q in r['M']]
  order,_=rank(dict(front=[g[0] for g in t['gt']],ignore=t['ignore']),det)
  ids=match(order,.5)
  for i,g in enumerate(t['gt']):
   if i not in ids:ms[:,CODES.index(g[1]),35]+=1
  if not order:continue
  zero=np.zeros((len(x),36));im=None
  labels=refine(r,sc,zero,recognize(sc,r['boxes'],'fusion-guard'),imgs)
  sim=(x@bank().T).max(1)
  for (q,b,_),idx in zip(order,ids):
   j=r['boxes'].index(b)
   old,reason=decide(labels[j],CODES,sc,j,sim[j],style=zero[j])
   diff+=old!=baseline[sha][tuple(b)]
   new,why=refine_lite(old,reason,CODES,sc,j,b)
   if cc in ('DE','FR') and new in ('Other',CODES[4]):
    if im is None:
     p=ROOT/'archive/images'/(sha+'.jpg')
     if not p.exists():p=src/'raw'/paths[sha]['path']
     assert hashlib.sha256(p.read_bytes()).hexdigest()==sha
     im=cv2.imread(str(p))
    new,why=regional(new,why,cc,im,b,x[j],q)
   new,why=recover_zone(new,why,CODES,x[j],q,cc)
   y=CODES.index(t['gt'][idx][1]) if idx!=None else 35
   ms[0,y,CODES.index(old)]+=1;ms[1,y,CODES.index(new)]+=1
   if old!=new:changes[y,CODES.index(old),CODES.index(new)]+=1
 print(s,diff,changes)
for i,m in enumerate(ms):
 print(i,len(seen),np.trace(m[1:,1:]),m[:,1:35].sum(),m[1:35,:].sum())
 np.savetxt(out/f'history{i}.matrix',m,fmt='%d',delimiter=',')
