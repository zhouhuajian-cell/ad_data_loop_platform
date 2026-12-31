from ro_fit2 import *
from ro_predict2 import refine
files=sorted((out/'extra').glob('*.npz'),key=lambda f:int(f.stem))
assert len(files)==248
xs=[];imgs=[];keys=[]
for f in files:
 with np.load(f) as q:xs.extend(q['X']);imgs.extend(q['im']);keys.extend(q['keys'])
m=dict(np.load(dest/'review_head.npz'));X=np.stack(xs)
L,N=evaluate(X,m)
head=np.load('semantic35.npz')
rank=np.maximum.reduce([L[:,1],N[:,1]*.8,(norm(X-m['mu'])@head['W'][:-1]+head['W'][-1])[:,6]])
idx=np.argsort(-rank)[:96]
contact(imgs,idx,out/'zone_low2.jpg',60)
pred=refine(np.zeros(len(X),int),np.zeros(len(X),int),L,N)
print('extra',len(X),sum(pred==6),idx[:5])
print('zone max',L[:,1].max(),N[:,1].max())
np.savez(dest/'extra.npz',X=X,keys=keys,rank=rank)
# Secondary panel: no new zone examples from the task are inferred as labels.
import csv
keys0=np.load('pool35.npz')
hold=json.load(open('SI.local'))
q=[k for k,j,_,_ in hold if j==0]
print('SI',len(q))
a=np.stack([np.load('scores/'+k+'.npz')['x'] for k in q])
l,n=evaluate(a,m)
from classify35 import Head
old=np.array([str(np.load('scores/'+k+'.npz')['code']) for k in q])
rc1=Head('.').infer(a,old,files=[Path('crop/'+k+'.png') for k in q])
codes=head['codes'].tolist()
before=np.array([codes.index(c) for c in old]);prior=np.array([codes.index(r['semantic']) for r in rc1])
print('SI-zone',sum(before==6),sum(prior==6),sum(refine(before,prior,l,n)==6))
print('icons',np.round(np.load(dest/'icons.npy')[[3053,7122,11603,15718,18591,5019,4204]],2))
