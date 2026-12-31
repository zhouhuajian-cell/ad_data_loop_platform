from focus import *
from pathlib import Path
import json,hashlib,collections
m=dict(np.load('focus-v3.npz'))
data=np.load('data.npz');X,k,y,old=[data[a] for a in ('X','keys','y','old')]
gt={key:(j,split) for key,j,split in json.load(open('split3.local'))}
extra=json.load(open('guard.json'))
blind=json.load(open('blind.json'))
def fetch(keys):
 x=[];o=[]
 for key in keys:
  with np.load('scores/'+key+'.npz') as a:x.append(a['x']);o.append(str(a['code']))
 return np.array(x),np.array(o)
train={key:j for key,(j,split) in gt.items() if split=='train' and j in (3,4,5,13,14)}
train.update({key:t[0] for key,t in extra.items() if t[1]!='nl' and t[0] in (10,12,14,15,16,18,19,20,21,22,23,24,25)})
tx,_=fetch(train)
z=norm(tx-m['mean'])
a=np.c_[z,np.ones(len(z))]
t=np.eye(3)[[j-3 if j in (3,4) else 2 for j in train.values()]]
w=np.linalg.solve(a.T@a+.16*np.eye(a.shape[1]),a.T@t)
m.update(triangle=w[:-1].astype('f'),tri_bias=w[-1].astype('f'))
np.savez('focus-v4.npz',**m)
base=Path('/data/models/tsr_sign_global/runs/rc15-20261229/detail')
hx=np.load(base/'train-crop.npy')
ref=np.vstack([hx,X[[gt.get(key,(None,''))[1]=='train' for key in k]],tx,X[np.char.startswith(k,'user')]])
res={'sha256':hashlib.sha256(Path('focus-v4.npz').read_bytes()).hexdigest(),'guard_train':len(tx)}
def evaluate(name,d):
 keys=list(d);y=np.array(list(d.values()))
 X,old=fetch(keys)
 mask=np.concatenate([(X[i:i+128]@ref.T).max(1)<.975 for i in range(0,len(X),128)])
 new,s=predict(X,old,m)
 out={'n':int(mask.sum())}
 for j,c in enumerate(C):
  def metrics(p):
   tp=int(sum(mask&(p==c)&(y==j)));fp=int(sum(mask&(p==c)&(y!=j)));fn=int(sum(mask&(p!=c)&(y==j)))
   return [tp,fp,fn,round(tp/max(1,tp+fp),4),round(tp/max(1,tp+fn),4),round(2*tp/max(1,2*tp+fp+fn),4)]
  out[c]=[metrics(old),metrics(new)]
 for j,idx in [(5,[3,4]),(6,[0]),(7,[1]),(8,[1]),(10,[3,4]),(9,[2])]:
  out[str(j)]=[int(sum(mask&(y==j)))]+[int(sum(mask&(y==j)&np.isin(p,[C[l] for l in idx]))) for p in (old,new)]
 print(name,out['n'],[(out[c][0][:2],out[c][1][:3]) for c in C],out['5'],out['10'])
 res[name]=out
 Path(name+'.local').write_text(json.dumps([[x,int(j),p,q] for x,j,p,q,ok in zip(keys,y,old,new,mask) if ok]))
evaluate('diagnostic',{key:v[0] for key,v in blind.items()})
evaluate('SI',{key:j for key,(j,split) in gt.items() if key[0].isdigit() and split=='val'})
evaluate('development',{key:j for key,(j,split) in gt.items() if key.startswith('ex_') and split=='val'})
evaluate('new',{key:t[0] for key,t in extra.items() if key not in train})
for case in ['ad','cona','rock']:
 x,o=fetch([p.stem for p in sorted(Path('scores').glob('var_'+case+'_*.npz'))])
 new,_=predict(x,o,m)
 res[case]=[dict(collections.Counter(v)) for v in (o,new)]
 print(case,res[case])
Path('summary.json').write_text(json.dumps(res,indent=2))
