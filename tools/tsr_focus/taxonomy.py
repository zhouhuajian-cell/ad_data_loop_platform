from pathlib import Path
import numpy as np, json, hashlib
base=Path('/data/models/tsr_sign_global/runs/rc15-20261229')
tax=json.load(open(base/'code/rc12_36.json'))['classes'][:35]
assert all(t['model_id']==i for i,t in enumerate(tax))
codes=[t['code'] for t in tax]+['Warning_FallingRocks','NonSign']
names=[t['cn_name'] for t in tax]+['注意落石','非交通牌']
byname={v:j for j,v in enumerate(names)}
def unit(x):return x/np.maximum(1e-6,np.linalg.norm(x,axis=-1,keepdims=True))
def train(X,y,weights):
 a=np.c_[X,np.ones(len(y),'f')]
 w=weights[:,None]
 return np.linalg.solve(a.T@(a*w)+np.eye(a.shape[1])*.14,a.T@(np.eye(37,dtype='f')[y]*w)).astype('f')
def first():
 prior=json.load(open(base/'detail/labels.json'))
 ix=[i for i,v in enumerate(prior) if v['source']=='train']
 X=np.load(base/'detail/train-crop.npy')[ix]
 y=np.array([codes.index(prior[i]['code']) if prior[i]['code'] in codes else 0 for i in ix])
 ext=json.load(open('ext.json'))
 m=[0,3,30,20,21,35,5,7,4,11]
 extra=[k for k,r in ext.items() if r[1] in ('be','de') and r[2]=='train' and r[0]<len(m)]
 X=np.vstack([X,[np.load('scores/'+k+'.npz')['x'] for k in extra]])
 y=np.r_[y,[m[ext[k][0]] if ext[k][0]!=0 else 6 for k in extra]]
 mu=X.mean(0)
 Z=unit(X-mu)
 w=np.clip((250/np.maximum(1,np.bincount(y)[y]))**.54,.12,3)
 return X,y,w,mu,train(Z,y,w)
def readrows():
 keys=[];info=[];xs=[];old=[]
 inv=json.load(open('inventory.local'))
 for f,id0 in inv.items():
  src=Path('crop/'+id0+'.json')
  meta=json.load(open(src))
  stem=Path(f).stem
  if not stem.replace('.','').isdigit():continue
  for z,box in enumerate(meta['boxes']):
   key=id0+'_'+str(z);file=Path('scores',key+'.npz')
   if not file.exists():continue
   with np.load(file) as d:
    xs.append(d['x']);old.append(str(d['code']))
   keys.append(key)
   info.append((f.split('/')[0],int(float(stem)),meta['sha'],box))
 return np.array(keys),info,np.stack(xs),np.array(old)
def scores(x,w):return x@w[:-1]+w[-1]
if __name__=='__main__':
 X,y,w,mu,W=first()
 np.savez('base35.npz',mu=mu,w=W)
 print(len(y),np.bincount(y))
