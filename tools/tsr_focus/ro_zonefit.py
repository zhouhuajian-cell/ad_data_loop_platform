from ro_fit2 import *
from ro_predict2 import refine
from classify35 import Head
from taxonomy import base
head=Head('.')
X,d,g,y=loadro()
tr,te=split(g,y)
m=dict(np.load(dest/'review_head.npz'))
ex=json.load(open('ext.json'));extra=json.load(open('guard.json'))
bank=[X[tr&(y==0)]];truth=[np.zeros(len(bank[0]))]
prior=json.load(open(base/'detail/labels.json'))
for c in (6,5,1,2,28,29,31):
 idx=[i for i,r in enumerate(prior) if r['source']=='train' and r['code']==head.codes[c]][:180 if c in (5,6) else 55]
 bank.append(np.load(base/'detail/train-crop.npy',mmap_mode='r')[idx]);truth.append(np.repeat(int(c==6),len(idx)))
for j in (0,6):
 keys=[k for k,r in ex.items() if r[0]==j and r[2]=='train' and r[1]!='nl']
 bank.append(np.stack([np.load('scores/'+k+'.npz')['x'] for k in keys]));truth.append(np.repeat(int(j==0),len(keys)))
Z=norm(np.vstack(bank)-m['mu']);t=np.concatenate(truth)
A=np.exp(3*(Z@Z.T-1));A.flat[::len(A)+1]+=.075
beta=np.linalg.solve(A,t)
np.savez(dest/'zone.npz',Z=Z,beta=beta)
def score(x):
 return np.concatenate([np.exp(3*(norm(x[i:i+512]-m['mu'])@Z.T-1))@beta for i in range(0,len(x),512)])
np.save(dest/'zonevotes.npy',score(X))
low=np.load(dest/'extra.npz')['X'];l,n=evaluate(low,m)
print('low-pass',sum(refine(np.zeros(len(l)),np.zeros(len(l)),l,n,zone=score(low))==6))
for panel in ['external','SI']:
 if panel=='external':data={k:int(v[0]==0) for k,v in extra.items() if v[0] in (0,6)}
 else:data={k:1 for k,j,o,p in json.load(open('SI.local')) if j==0}
 keys=list(data);xx=np.stack([np.load('scores/'+k+'.npz')['x'] for k in keys])
 old=np.array([str(np.load('scores/'+k+'.npz')['code']) for k in keys])
 new=head.infer(xx,old,files=[Path('crop/'+k+'.png') for k in keys])
 basecode=np.array([head.codes.index(v) for v in old]);first=np.array([head.codes.index(v['semantic']) for v in new])
 l,n=evaluate(xx,m);votes=score(xx)
 second=refine(basecode,first,l,n,zone=votes)
 gt=np.array(list(data.values()))
 print(panel,len(gt),gt.sum(),[(int(sum((p==6)&(gt==1))),int(sum((p==6)&(gt==0)))) for p in (basecode,first,second)])
 print('extra zone scores',np.round(votes[(gt==1)&(first!=6)],2))
