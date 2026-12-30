"""Multi-label ridge rankers over immutable, normalized image features."""
import numpy as np
import math

def unit(x):
    z=np.asarray(x,dtype=np.float64)
    if z.ndim!=2 or not np.isfinite(z).all():raise ValueError("features")
    norms=np.linalg.norm(z,axis=1,keepdims=True)
    if np.any(norms<1e-8):raise ValueError("empty embedding")
    return z/norms

def ridge(x,y,penalty):
    # Balanced sample weights, intercept unpenalized. Dual solve for small samples.
    if not penalty>0 or not set(y)=={0,1}:raise ValueError("class support")
    n=len(y)
    weight=n/(2*np.bincount(y)[y])
    mean=np.average(x,axis=0,weights=weight)
    z=(x-mean)*np.sqrt(weight[:,None])
    rhs=np.sqrt(weight)*(2*y-1)
    if n<x.shape[1]:
        w=z.T@np.linalg.solve(z@z.T+penalty*np.eye(n),rhs)
    else:
        w=np.linalg.solve(z.T@z+penalty*np.eye(z.shape[1]),z.T@rhs)
    return w,-float(mean@w)

def standardized(x,w):
    scores=x@w
    sd=max(float(scores.std()),1e-7)
    return w/sd,-float(scores.mean()/sd)

def average_precision(y,s):
    if not y.sum():return None
    order=np.argsort(-s,kind='stable')
    hits=y[order].cumsum()
    ends=np.flatnonzero(np.r_[np.diff(s[order])!=0,True])
    return float((np.diff(np.r_[0,hits[ends]])*hits[ends]/(ends+1)).sum()/y.sum())

def cutoff(y,s):
    if not set(y)=={0,1}:return np.nan
    def quality(t):
        pred=s>=t
        return 2*int(y[pred].sum())/(int(y.sum())+int(pred.sum())),t
    return float(max(set(s),key=quality))

def metrics(y,s,t):
    if len(y)!=len(s) or not np.isfinite(s).all():raise ValueError("scores")
    k=math.ceil(len(y)/4)
    hits=int(y[np.argsort(-s,kind='stable')[:k]].sum())
    g=int(y.sum())
    res=dict(n=len(y),positives=g,ap=average_precision(y,s),budget=k,hits=hits,
             recall_at_budget=hits/g if g else None)
    if math.isfinite(t):
        yes=s>=t;tp=int(y[yes].sum());p=int(yes.sum())
        res.update(tp=tp,fp=p-tp,fn=g-tp,precision=tp/p if p else None,recall=tp/g if g else None,f1=2*tp/(p+g) if p+g else None)
    return res

def fit(train_x,train_y,dev_x,dev_y,prompts,cfg):
    train_x,dev_x,prompts=map(unit,(train_x,dev_x,prompts))
    assert train_y.shape==(len(train_x),len(prompts)) and dev_y.shape==(len(dev_x),len(prompts))
    if not all(np.isin(y,[-1,0,1]).all() for y in (train_y,dev_y)):raise ValueError('labels')
    models=[];summary=[]
    for j,text in enumerate(prompts):
        keep=train_y[:,j]>=0;valid=dev_y[:,j]>=0
        x=train_x[keep];y=train_y[keep,j].astype(int)
        a=dev_x[valid];b=dev_y[valid,j].astype(int)
        if not len(x):raise ValueError('no reviewed training images')
        base,offset=standardized(x,text)
        ready=int(y.sum())>=cfg['min_train_pos'] and int((y==0).sum())>=cfg['min_train_neg']
        if ready:
            head,_=ridge(x,y,cfg['regularization'])
            linear,bias=standardized(x,head)
        else:linear,bias=base,offset
        def combine(mix):
            return (1-mix)*base+mix*linear,(1-mix)*offset+mix*bias
        def quality(mix):
            w,c=combine(mix)
            return average_precision(b,a@w+c),-mix
        calibrated=set(b)=={0,1}
        best=max(cfg['mix_weights'],key=quality) if ready and calibrated else 0
        w,c=combine(best)
        params=[]
        for weight,const in [(base,offset),(linear,bias),(w,c)]:
            params.append(np.r_[weight,const,cutoff(b,a@weight+const)])
        models.append(params)
        summary.append(dict(category=cfg['classes'][j],train_n=len(y),train_pos=int(y.sum()),dev_n=len(b),
                    dev_pos=int(b.sum()),trained=bool(ready),calibrated=calibrated,mix=best,
                    text_ap=average_precision(b,a@base+offset),linear_ap=average_precision(b,a@linear+bias) if ready else None))
    return np.asarray(models),summary

def predict(x,model,variant=2):
    x=unit(x)
    if model.ndim!=3 or model.shape[1]!=3 or model.shape[-1]!=x.shape[1]+2:raise ValueError('feature mismatch')
    return x@model[:,variant,:-2].T+model[:,variant,-2]
