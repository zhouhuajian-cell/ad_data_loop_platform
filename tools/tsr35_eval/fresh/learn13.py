from train6 import *
from core35 import iou
from collections import Counter
labels=[targets[6],targets[7],'E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_START','E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END','shared','Other']
def fit():
 x=[];y=[];w=[]
 def add(v,k,weight):
  x.append(v);y.append(labels.index(k) if k in labels else 5);w.append(weight)
 for d in ['v10','v11','v12','v13']:
  for r,v in zip(read(d+'/de.local'),np.load(d+'/de.npz')['features']):
   if d=='v13' and r[0]!='train':continue
   add(v,'shared' if r[1]=='pedestrian_bicycle:designated' else r[2],2.)
 for d in ['v5','r2','v6','v7','v9','v10','v11','real35']:
  gt={r['sha']:r for r in read(d+'/test.json')}
  for n in range(0,len(gt),12):
   keys=read(f'{d}/sem/{n}.json')
   if not keys:continue
   for (sha,j),v in zip(keys,np.load(f'{d}/sem/{n}.npz')['features']):
    b=read(f'{d}/det/{sha}.json')[j]['box']
    i,k=max([(iou(b,o),t) for o,t,_ in gt[sha]['gt']]+[(0,'')])
    if i<.55 or gt[sha]['country']=='ID':continue
    add(v,k,5. if k in labels[:4] else .6)
 for r,v in zip(read('oracle-keys.json'),np.load('oracle.npz')['features']):
  if r[1]!='ID':add(v,r[-1],4 if r[-1] in labels[:4] else .45)
 # Additional historical German negatives including prohibitions and mandatory arrows.
 xx=np.load('v5/site.npy',mmap_mode='r')
 for j,r in enumerate(read('v5/site.local')):
  if r[0]=='DE' and r[2] not in ('none','Other'):add(xx[j],r[2],1.)
 x=np.stack(x);w=np.array(w,'f');y=np.array(y)
 mean=np.average(x,axis=0,weights=w);a=norm(x-mean)
 z=np.c_[a,np.ones(len(a),'f')]
 lhs=z.T@(z*w[:,None]);lhs.flat[::lhs.shape[0]+1]+=1.2
 beta=np.linalg.solve(lhs,z.T@(np.eye(len(labels),dtype='f')[y]*w[:,None]))
 np.savez('v13/net.npz',mean=mean,beta=beta)
 print(Counter(y))
def logits(x,m):
 return np.c_[norm(x-m['mean']),np.ones(len(x),'f')]@m['beta']
if __name__=='__main__':fit()
