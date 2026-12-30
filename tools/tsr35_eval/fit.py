from core35 import *
import pickle
from scipy.special import expit
from rc11_metrics import rank,match,centered
from collections import Counter,defaultdict

def read(s):return pickle.loads(Path(s+'.pkl').read_bytes())
def learn(train):
    feats=[];out=[]
    for sha,c,g,rs in train:
        for box,q,old,label,z in rs:
            if label=='Other':continue
            ov,j=max([(iou(box,h[0]),i) for i,h in enumerate(g['gt'])]+[(0.,-1)])
            if ov<.5 and centered(box,g['ignore']):continue
            feats.append(z);out.append(int(ov>=.5 and label==g['gt'][j][1]))
    X=np.array(feats);y=np.array(out)
    mu=X.mean(0);sd=X.std(0).clip(.12)
    A=np.c_[np.ones(len(X)),(X-mu)/sd]
    reg=np.diag([0]+[8]*X.shape[1])
    w=np.zeros(A.shape[1])
    for _ in range(20):
        p=expit(A@w)
        step=np.linalg.solve((A.T*(p*(1-p)))@A+reg,A.T@(p-y)+reg@w)
        w-=step
        if max(abs(step))<1e-7:break
    return dict(mu=mu,sd=sd,w=w)
def propose(rows,model):
    result=[]
    for b,q,old,label,z in rows:
        p=expit((z-model['mu'])/model['sd']@model['w'][1:]+model['w'][0])
        result.append((b,q,old,label,p))
    return result
def infer(scored,extra,recover,demote):
    det=[];v={}
    for b,q,old,label,p in scored:
        if q is None:continue
        det.append((b,q))
        if old=='Other':v[tuple(b)]=label if p>=recover else old
        else:v[tuple(b)]=old if p>=demote else 'Other'
    for b,q,old,label,p in sorted(scored,key=lambda r:-r[-1]):
        if q is None and label!='Other' and p>=extra and all(iou(b,b1)<.4 for b1,_ in det):
            det.append((b,float(.01*p)));v[tuple(b)]=label
    return det,v
def score(data,rule):
    tab=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    background=false=0
    for sha,c,g,rows in data:
        det,v=infer(rows,*rule)
        update(g,det,v,tab[c],Counter())
        if not g['gt']:
            background+=1
            false+=int(any(not centered(b,g['ignore']) for b,q in det))
    result=summarize(tab)
    result['background']=[background,false]
    return result
def metrics(r,sz='all'):
    t=r['all'][sz]
    return [round(x,2) for k in ['DETECT','BUSINESS'] for x in pr(t[k])]+[t['BUSINESS']['tp_gt'],t['BUSINESS']['pred'],t['BUSINESS']['located']]
def prep(data,model):return [(sha,c,t,propose(r,model)) for sha,c,t,r in data]
base=(2,2,0)
if __name__=='__main__':
 model=learn(read('transfer'))
 np.savez('model.npz',**model)
 data=prep(read('cal'),model)
 for f in [base]+[(e,2,0) for e in (.97,.90,.80,.70,.60,.5,.4)]+[(2,r,0) for r in (.9,.8,.7,.6,.5,.4)]+[(2,2,v) for v in (.05,.15,.25,.4,.5)]:
    z=score(data,f)
    print(f,metrics(z),metrics(z,'combined'),z['background'])
