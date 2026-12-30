from expert import *
from tsr_open_set import score_tags
def fit():
 labs=load(ROOT/'detail/labels.json')
 ix=[i for i,r in enumerate(labs) if r['source'] in ('train','panoramax')]
 X=np.load(ROOT/'detail/train-crop.npy')[ix]
 y=[CODES.index(labs[i]['code']) for i in ix]
 aux=np.load('extra.npz')['features']
 manifest=load('dev-labels.json')
 ys=[CODES.index(lab) for lab,sha,c in manifest]*3
 assert len(ys)==len(aux)
 A=np.vstack([X,aux]); y=np.array(y+ys)
 weights=np.bincount(y)[y].astype('f')**(-.5)
 weights/=weights.mean();weights[-len(ys):]*=1.8
 mean=np.average(A,axis=0,weights=weights)
 Z=np.c_[normalize(A-mean),np.ones(len(y),'f')]
 L=Z.T@(weights[:,None]*Z);L.flat[::len(L)+1]+=1.6
 beta=np.linalg.solve(L,Z.T@(np.eye(36,dtype='f')[y]*weights[:,None]))
 np.savez('expert2.npz',mean=mean,beta=beta,aux=normalize(aux-mean),labels=np.array(ys))
def cue(x,im,model,sc):
 a=normalize(x-model['mean'])
 p=np.c_[a,np.ones(len(x),'f')]@model['beta']
 sim=a@model['aux'].T
 output=[]
 for i,v in enumerate(p):
  j=int(v.argmax()); cls=CODES[j];q=float(v[j]);lead=float(q-np.partition(v,-2)[-2])
  tag=''
  if cls in WEAK:
   close=sim[i,model['labels']==j].max(initial=0)
   alt=sim[i,model['labels']!=j].max(initial=0)
   weak=sc['support'][i,LABELS.index(cls)]
   evidence=max(float(sc['probe'][i,j]),float(sc['fusion'][i,j]),float(weak))
   # Weak classes may be supported by a template family or by two distinct classifiers.
   if q>=.34 and lead>=.11 and ((close>.55 and close>alt+.06) or (evidence>=.50 and q>=.47 and lead>=.17)):
    tag=cls
  output.append((tag,q,lead))
 return output

def decide_v2(info,help_,rejected,b,q,cut,enable_small=True,enable_weak=True):
 code,reason,risk,average,probe,agree=info
 small=short_side(b)<24
 weak,strength,lead=help_
 if rejected and ((rejected in ('height','weight') and code=='max_speed') or (rejected=='rocks' and code=='Warning_Child') or (rejected=='outside' and code in ('max_speed','Warning_Child'))):
  return 'Other' if q>=cut else None
 if enable_weak and weak and code=='Other' and short_side(b)>=11 and reason not in ('negative','invalid'):
  if q>=cut or (q>=.5 and strength>=.45 and lead>=.2):return weak
 if q>=cut:return code
 if not enable_small or not small or code=='Other':return None
 if q>=.5 and average>=.72 and agree and (probe>=.32 or average>=.92):return code
 return None
if __name__=='__main__':fit()
