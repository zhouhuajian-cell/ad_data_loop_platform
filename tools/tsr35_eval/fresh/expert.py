"""Four rare-class visual experts plus conditional low-score box recovery.
All thresholds set using historical panels. Local CPU only."""
from core35 import *
from rc15_weak_data import LABELS
from scipy.special import expit
from collections import Counter,defaultdict
from rc11_metrics import rank,match
from rc12_signnet import crop
import cv2
cv2.setNumThreads(1)
WEAK=['E_SIGN_CITY_LIMIT','E_SIGN_BICYCLE_STREET_START','E_SIGN_BICYCLE_STREET_END','E_SIGN_PEDESTRIAN_ZONE_END']
def normalize(x):
 return x/np.maximum(1e-6,np.linalg.norm(x,axis=1,keepdims=True))
def train():
 # Don't train on transfer, calibration, site or new panels.
 rows=load(ROOT/'detail/labels.json')
 ix=[i for i,r in enumerate(rows) if r['source'] in ('train','panoramax')]
 y=np.array([CODES.index(rows[i]['code']) for i in ix])
 X=np.load(ROOT/'detail/train-crop.npy')[ix]
 avg=X.mean(0)
 z=normalize(X-avg)
 # Fit one-vs-rest with regularization, independent of prior ensemble.
 Z=np.c_[z,np.ones(len(z),'f')]
 target=np.eye(36,dtype='f')[y]
 freq=np.bincount(y)[y].astype('f')
 wt=(freq/np.median(freq))**(-.52)
 A=Z.T@(wt[:,None]*Z)
 A.flat[::len(A)+1]+=2.
 beta=np.linalg.solve(A,Z.T@(target*wt[:,None]))
 np.savez('expert.npz',mean=avg,beta=beta)
 print('support',len(ix),{k:sum(y==CODES.index(k)) for k in WEAK})
def evidence(x,sc,model):
 z=normalize(x-model['mean'])
 score=np.c_[z,np.ones(len(z),'f')]@model['beta']
 sc['ridge']=score
 a=np.stack([sc[n] for n in ('base','whole','real','extended','control')])
 sc['fusion']=a.mean(0)
 sc['peak']=a.max(0)
 sc['support']=np.stack([sc['weak0'],sc['weak1']]).min(0)
 return sc
def select(old,sc,i):
 if old!='Other':return None
 c=sc['ridge'][i];k=int(c.argmax())
 if CODES[k] not in WEAK:return None
 vote=sc['support'][i,LABELS.index(CODES[k])]
 avg=sc['fusion'][i,k];high=sc['peak'][i,k];probe=sc['probe'][i,k]
 return [CODES[k],float(c[k]),float(c[k]-np.partition(c,-2)[-2]),float(vote),float(avg),float(high),float(probe)]
def compute(r,sc,im,features,model):
 boxes=r['boxes']
 if not boxes:return []
 raw=recognize(sc,boxes,'fusion-guard')
 style=np.zeros((len(boxes),36))
 base=refine(r,sc,style,raw,im)
 sim=(features@bank().T).max(axis=1)
 sc=evidence(features,sc,model)
 rows=[]
 for i,b in enumerate(boxes):
  code,why=decide(base[i],CODES,sc,i,sim[i],style=style[i])
  k=CODES.index(code)
  risk=select(code,sc,i) if why not in ('invalid','negative') else None
  rows.append([code,why,risk,float(sc['fusion'][i,k]),float(sc['probe'][i,k]),int(sc['ridge'][i].argmax())==k])
 return rows
def support(risk):
 if not risk:return 0
 code,strength,lead,support,avg,high,probe=risk
 return int(strength>=.27 and lead>=.10 and (support>=.2 or probe>=.40 or avg>=.25))+int(strength>=.40 and lead>=.2 and (support>=.35 or probe>=.70 or avg>=.35))+int(strength>=.54 and lead>=.25 and max(support,probe,avg)>=.65)
def policy(code,why,risk,avg,probe,agree,box,q,cut,mode):
 size=short_side(box)
 weak=support(risk)
 label=code
 if mode and weak>=mode and size>=12:label=risk[0]
 if q>=cut:return label
 if not mode or label=='Other':return None
 if label in WEAK and weak>=2 and q>=.55:return label
 if size>=24:return None
 if q>=.48 and avg>=.72 and agree and (probe>=.32 or avg>=.92):return label
 return None
if __name__=='__main__':train()
