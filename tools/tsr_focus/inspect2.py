from ro_report import *
from focus import norm
from taxonomy import base
d,im,X=prepare()
m=np.load('semantic35.npz');z=norm(X-m['mu'])
np.savez('ro_feats.npz',X=X,im=im,d=np.array([v[2:4] for v in d]))
ref=np.load('data.npz');r=norm(ref['X']-m['mu'])
q=np.load('pool35.npz');s=norm(q['X']-m['mu'])
tr=json.load(open('dataset35.local'))['train']
scores=z@m['W'][:-1]+m['W'][-1]
reg=np.load('focus-v4.npz');a=norm(X-reg['mean'])
rank=np.maximum.reduce([scores[:,6],(a@reg['guard']+reg['intercept'])[:,0],(z@s[[tr.get(k)==6 for k in q['keys']]].T).max(1),z@m['prototypes'][2]])
contact(im,np.argsort(-rank)[:120],out/'zones2.jpg',58)
for j in [20,21,30,3,6]:
 ids=[i for i,v in enumerate(d) if j in v[2:4]]
 contact(im,ids,out/f'check{j}.jpg',65)
 print(j,[(i,d[i][2],d[i][3]) for i in ids][:8])
print('group count',len(set(str(Path(r['path']).parent) for r in rows)))
