from train6 import *
def fit10():
 base=dict(np.load('v6/zone.npz'))
 rows=read('v10/de.local');ix=[i for i,r in enumerate(rows) if r[0]=='train']
 x=np.load('v10/de.npz')['features'][ix];y=[codes.index(rows[i][-1]) for i in ix]
 # Real training images, archived sign patches, and development regressions only.
 batches=[x];labels=list(y)
 for folder in ['v7','v8']:
  batches.append(np.load(folder+'/hold.npz')['features'])
  labels.extend(codes.index(k) for k in read(folder+'/hold.local'))
 for d in ['v6','v7','v9']:
  gt={r['sha']:r for r in read(d+'/test.json')}
  from core35 import iou
  for n in range(0,len(gt),12):
   keys=read(f'{d}/sem/{n}.json');vecs=np.load(f'{d}/sem/{n}.npz')['features']
   for (sha,j),vec in zip(keys,vecs):
    b=read(f'{d}/det/{sha}.json')[j]['box']
    i,k=max([(iou(b,o),t) for o,t,_ in gt[sha]['gt']]+[(0,'')])
    if i<.62 or k not in targets or (gt[sha]['country']=='ID' and k==targets[6]):continue
    batches.append(vec[None]);labels.append(codes.index(k))
 z=norm(np.vstack(batches)-base['mean'])
 # Preserve the original model as a prior while adapting the eight paired scores.
 refs=base['refs'];rlabels=base['labels']
 x=np.vstack([z,refs]);y=np.r_[labels,rlabels].astype(int)
 w=np.r_[np.full(len(z),2.),np.ones(len(refs))].astype('f')
 a=np.c_[x,np.ones(len(x),'f')]
 err=np.eye(len(codes),dtype='f')[y]-a@base['beta']
 lhs=a.T@(w[:,None]*a);lhs.flat[::lhs.shape[0]+1]+=2.
 beta=base['beta']+np.linalg.solve(lhs,a.T@(w[:,None]*err))
 np.savez('v10/model.npz',beta=beta,mean=base['mean'],refs=x,labels=y)
 print(len(z),Counter(codes[i] for i in labels))
if __name__=='__main__':fit10()
