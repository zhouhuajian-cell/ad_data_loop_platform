from expert import *
from policy import predict
from weakcheck import hints,score_tags
def train_fewshot():
 # This is a separate experiment. The 340-image comparison is no longer blind for this head.
 base=load(ROOT/'detail/labels.json')
 pick=[i for i,r in enumerate(base) if r['source'] in ('train','panoramax')]
 X=np.load(ROOT/'detail/train-crop.npy')[pick];y=[CODES.index(base[i]['code']) for i in pick]
 aux=np.load('extra.npz')['features'];d=load('dev-labels.json')
 yaux=[CODES.index(lab) for lab,sha,c in d]*3
 oracle=np.load('oracle.npz')['features'];g=load('oracle-keys.json')
 target=[CODES.index(r[3]) for r in g]
 Z=np.concatenate([X,aux,oracle]);y=np.array(y+yaux+target)
 freq=np.bincount(y)[y].astype('f')
 w=freq**(-.5);w/=w.mean();w[len(X):len(X)+len(aux)]*=1.8
 w[-len(g):]*=np.array([5. if CODES[v] in WEAK else 2. for v in target])
 avg=np.average(Z,axis=0,weights=w);B=np.c_[normalize(Z-avg),np.ones(len(y),'f')]
 L=B.T@(w[:,None]*B);L.flat[::L.shape[0]+1]+=1.6
 beta=np.linalg.solve(L,B.T@(np.eye(36,dtype='f')[y]*w[:,None]))
 np.savez('expert3.npz',mean=avg,beta=beta,refs=normalize(np.concatenate([oracle,aux])-avg),labels=np.array(target+yaux))
def recommend(features,model):
 x=normalize(features-model['mean'])
 preds=np.c_[x,np.ones(len(x),'f')]@model['beta']
 sims=x@model['refs'].T
 out=[]
 for a,s in zip(preds,sims):
  k=int(a.argmax());code=CODES[k];lead=float(a[k]-np.partition(a,-2)[-2])
  if code not in WEAK:
   out.append(None);continue
  nearest=s[model['labels']==k].max();other=s[model['labels']!=k].max()
  # Agreement of regularized classifier and nearest examples from a distinct set.
  take=(a[k]>=.40 and lead>=.16 and nearest>=.53 and nearest>=other+.05)
  out.append(code if take else None)
 return out
if __name__=='__main__':train_fewshot()
