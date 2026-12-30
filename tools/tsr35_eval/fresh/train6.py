from targets6 import *
import numpy as np
from pathlib import Path
from collections import Counter
def norm(x):return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-6)
def read(p):return json.loads(Path(p).read_bytes())
def fit():
 detail=Path('/data/models/tsr_sign_global/runs/rc15-20261229/detail')
 base=read(detail/'labels.json')
 ii=[i for i,r in enumerate(base) if r['source'] in ('train','panoramax')]
 extra=read('v6/library.local');ix=[i for i,r in enumerate(extra) if r[0]!='val']
 y0=[base[i]['code'] for i in ii]
 yo=[r[3] for r in read('oracle-keys.json')];yn=[extra[i][-1] for i in ix]
 Z=np.concatenate([np.load(detail/'train-crop.npy')[ii],np.load('oracle.npz')['features'],np.load('v6/library.npz')['features'][ix]]).astype('f')
 aux=np.load('v6/aux.npz');Z=np.vstack([Z,aux['x']]);yn.extend(aux['labels'].tolist())
 y=np.array([codes.index(t) for t in y0+yo+yn])
 w=np.array([1 if c not in targets else 2 for c in y0]+[2 if c not in targets else 5 for c in yo]+[6]*len(yn),dtype='f')
 w*=np.minimum(3,(150/np.bincount(y)[y])**.35)
 mean=np.average(Z,axis=0,weights=w)
 X=norm(Z-mean)
 A=np.c_[X,np.ones(len(X),'f')]
 L=A.T@(A*w[:,None]);L.flat[::L.shape[0]+1]+=1.25
 beta=np.linalg.solve(L,A.T@(np.eye(len(codes),dtype='f')[y]*w[:,None]))
 np.savez('v6/zone.npz',mean=mean,beta=beta,refs=X[len(ii):],labels=y[len(ii):])
 print(len(y),Counter(k for k in yn if k in targets))
def score(x,m):
 a=norm(x-m['mean']);s=np.c_[a,np.ones(len(a),'f')]@m['beta'];z=a@m['refs'].T
 out=[]
 for r,v in zip(s,z):
  k=int(r.argmax());key=codes[k]
  if key not in targets:out.append(None);continue
  diff=r[k]-np.partition(r,-2)[-2];near=float(v[m['labels']==k].max());opp=float(v[m['labels']!=k].max())
  out.append((key,float(r[k]),float(diff),near,near-opp))
 return out
if __name__=='__main__':fit()
