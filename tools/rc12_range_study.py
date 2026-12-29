"""Fit only on the historical calibration panels. All lower-priority hits remain unmodified."""
import json,math,sys
from pathlib import Path
import numpy as np
from collections import Counter
from rc11_common import check,save,digest,verified
from rc11_metrics import COUNTRY_SHA,PANEL_SHA,pinned,rank,match,short_side
from rc10_pr_fusion import confidence,Policy,logit

def panel(root,name):
    cfg=pinned(root/'config/countries.json',COUNTRY_SHA)
    stamp=pinned(root/'panels1/panels.json',PANEL_SHA)
    if name=='background':
        ne=pinned(root/'negcal1/ready.json','73ba6af5685bf2c104e192635443af6dc668c8554459cbfc35e78a9e9ef54728')
        src=verified(root/'negcal1/negative.jsonl',ne['images'])
    else:src=verified(root/'panels1'/(name+'.jsonl'),stamp['panels'][name])
    data={x['sha']:x for x in map(json.loads,src.splitlines())}
    folder=root/'features'
    meta= json.loads((folder/'ready.json').read_bytes())
    feat=verified(folder/(name+'.jsonl'),meta['outputs'][name]['digest'])
    for r in map(json.loads,feat.splitlines()):
        t=data.pop(r['sha'])
        cc=t['country']
        cut=cfg['thresholds'].get(cc,cfg['generic'])
        dets=[dict(box=h['box'],score=confidence(h,Policy()),source=h)for h in r['hits']]
        yield t,cut,dets
    check(not data,'coverage')

def features(d):
    h=d['source'];v=h['scores']
    x,y,r,b=d['box']
    aspect=abs(math.log((r-x)/(b-y)))
    return [logit(h['detection']),logit(h['face_score']),logit(h['surround_score']),
            len(v),float('primary'in v),float('control'in v),float('tile'in v),float(len(v)==1),
            min(aspect,2.),math.log(short_side(d['box'])),float(x<3 or y<3),min(v.values()),max(v.values())]

def fit(records):
    X=[];y=[];base=[]
    for t,cut,dets in records:
        selected,_=rank(t['labels'],dets)
        ids=match(selected,.5)
        lookup={(tuple(d['box']),d['score']):d for d in dets}
        for (s,b,_),i in zip(selected,ids):
            if short_side(b)<24: continue
            X.append(features(lookup[tuple(b),s]));y.append(int(i is not None));base.append(s>=cut)
    X,y,base=np.array(X),np.array(y),np.array(base)
    avg=X.mean(0);std=X.std(0).clip(.001)
    A=np.c_[np.ones(len(y)),(X-avg)/std]
    w=np.zeros(A.shape[1]);ridge=np.diag([0.]+[6.]*(len(w)-1))
    for _ in range(35):
        prob=1/(1+np.exp(-np.clip(A@w,-30,30)))
        H=A.T@((prob*(1-prob))[:,None]*A)+ridge
        step=np.linalg.solve(H,A.T@(prob-y)+ridge@w)
        w-=step
        if np.max(np.abs(step))<1e-7:break
    # Maximize correctly localized proposals at no loss in development precision.
    goal=max(.95,y[base].mean())
    order=np.argsort(-(A@w))
    tp=np.cumsum(y[order]);precision=tp/np.arange(1,len(tp)+1)
    yes=np.flatnonzero(precision>=goal)
    check(len(yes)>0,'no eligible cut')
    best=max(yes,key=lambda i:(tp[i],precision[i]))
    return dict(mean=avg.tolist(),std=std.tolist(),coef=w.tolist(),cut=float((A@w)[order[best]]),
                samples=len(y),baseline_p=float(y[base].mean()),dev_p=float(precision[best]),dev_tp=int(tp[best]))

def choose(d,params,cut):
    if short_side(d['box'])<24 or params is None:return d['score']>=cut
    w=params['coef']
    value=w[0]+sum(a*(x-b)/c for a,x,b,c in zip(w[1:],features(d),params['mean'],params['std']))
    return value>=params['cut']

def analyze(stream,params):
    results={}
    for r,cut,dets in stream:
        labels=r['labels']
        for mode in ['baseline','rescore','supplement']:
            valid=[d for d in dets if choose(d,None if mode=='baseline' else params,cut) or
                   (mode=='supplement' and d['score']>=cut)]
            ranked,_=rank(labels,valid)
            ids=match(ranked,.50)
            found=set(ids)
            for band in ('medium','near','combined','all'):
                def inside(b):
                    edge=short_side(b)
                    return {'medium':24<=edge<48,'near':edge>=48,'combined':edge>=24,'all':True}[band]
                true=[j for j,b in enumerate(labels['front']) if inside(b)]
                picked=[g for det,g in zip(ranked,ids)if inside(det[1])]
                counts=Counter(gt=len(true),tp_gt=len(found.intersection(true)),pred=len(picked),
                               tp_pred=sum(g is not None for g in picked))
                for cc in ['all',r['country']]:
                    results.setdefault('/'.join([cc,mode,band]),Counter()).update(counts)
    for k,t in results.items():
        t['p']=t['tp_pred']/t['pred'] if t['pred'] else None
        t['r']=t['tp_gt']/t['gt'] if t['gt'] else None
    return results

if __name__=='__main__':
    p=Path(sys.argv[1]);out=p/'rc12/range'
    dev=list(panel(p/'metrics','calibration'))+list(panel(p/'metrics','background'))
    cfg=fit(dev)
    save(out/'calibrator.json',cfg)
    data={}
    for name in ('native','external','site'):
        z=analyze(panel(p/'metrics',name),cfg)
        data[name]=z
        print(name,[(k,round(v['p']*100,2),round(v['r']*100,2))for k,v in z.items()if k.startswith('all/')and k.endswith('/combined')],flush=True)
    save(out/'calibrated-results.json',data)
