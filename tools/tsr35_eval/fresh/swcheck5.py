from validate_panel import *
from rc15_weak_data import context
from rc12_signnet import crop
from collections import Counter
def infer5(crops,wides,boxes,dest):
 import semantic5 as sem
 sem.dump(dest,crops,wides)
 sc=dict(np.load(dest+'.npz'))
 for k in ['real','control','extended']:sc[k]=np.mean([sc[k+str(j)]for j in (1501,1502,1503)],axis=0)
 pred=compute(dict(country='',boxes=boxes),sc,np.stack(crops),sc['features'],dict(np.load('expert2.npz')))
 return pred,sc
def sims():
 trials=load('v5/sweep.local')
 im=[cv2.imread(t[-2]) for t in trials]
 b=[t[-1] for t in trials]
 p,sc=infer5([crop(a,c) for a,c in zip(im,b)],[context(a,c) for a,c in zip(im,b)],b,'v5/swcheck')
 res=[]
 for t,v in zip(trials,p):
  want='Warning_Child' if t[3]=='warning_children' else ('Ban_NoEntry' if t[3]=='prohibition_no_entry' else 'max_speed')
  res.append(t[:8]+[want,v[0]])
 Path('v5/swcheck.local').write_text(json.dumps(res))
 print(Counter((r[6],r[-2],r[-1])for r in res))
if __name__=='__main__':sims()
