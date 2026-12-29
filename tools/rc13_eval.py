"""Development-only fusion. No fitting on native, external, or site."""
from collections import Counter,defaultdict
from pathlib import Path
import math,sys,json
import numpy as np
from rc11_common import verified,check,digest
from rc11_metrics import indexed,iou,rank,match,short_side,valid_box
from rc12_range_study import panel
from rc10_pr_fusion import logit,confidence,Policy

TARGET=('AT','CZ')
MODES=('M','MF','ML','MLF')
BANDS=('medium','near','combined','all')


def load(home,name,detail=False):
    large=home/'large'
    pin=json.loads((large/'ready.json').read_bytes())['outputs'][name]['digest']
    aux=indexed(verified(large/(name+'.jsonl'),pin),name)
    focus=indexed((home/('focus-'+name+'.jsonl')).read_bytes(),name)
    zoom=indexed((home/("detail-"+name+".jsonl")).read_bytes(),name) if detail else {}
    for t,cut,ds in panel(home.parent/'metrics',name):
        sid=t['sha']
        other=aux.pop(sid)['hits']
        if name in ('calibration','background') or t['country'] in TARGET:
            extra=focus.pop(sid)['hits']
            if detail:extra=extra+[b[:5]+[6+b[5]] for b in zoom.pop(sid)['hits']]
            for b in extra:
                check(len(b)==6 and valid_box(b[:4]) and type(b[4]) is float and 0<=b[4]<=1,'local proposal')
        else:extra=[]
        yield t,cut,ds,other,extra
    check(not aux and not focus and not zoom,'extra images')


def combine(ds,other,extra,mode):
    proposals=[]
    for stream,hits in [('M',[d['source'] for d in ds]),('L',other)]:
        if stream in mode:
            for h in hits:
                proposals.append((confidence(h,Policy()),h['box'],stream,h))
    for b in extra:
        k='F' if b[5]<6 else 'D'
        if k in mode:proposals.append((b[4],b[:4],k,{}))
    groups=[]
    for det in sorted(proposals,key=lambda a:-a[0]):
        sim,j=max([(iou(g[0][1],det[1]),i) for i,g in enumerate(groups)],default=(0,0))
        if sim>=.48:groups[j].append(det)
        else:groups.append([det])
    out=[]
    for g in groups:
        den=sum(.05+s for s,*_ in g)
        box=[round(sum(b[i]*(.05+s) for s,b,_,_ in g)/den) for i in range(4)]
        if short_side(box)<20:continue
        x,y,r,b=box
        features=[abs(math.log((r-x)/(b-y))),math.log(short_side(box)),g[0][0]]
        for stream in mode:
            part=[a for a in g if a[2]==stream]
            sc=part[0][0] if part else 0.
            features.extend([int(bool(part)),sc,logit(sc) if part else 0.,min(3,len(part))])
            if stream in 'ML':
                h=part[0][3] if part else {}
                features.extend([h.get('detection',0),len(h.get('scores',{})),
                                 h.get('face_score',0),h.get('surround_score',0)])
        out.append(dict(box=box,score=g[0][0],features=features))
    return out


def train(dev,mode):
    x=[];y=[]
    for t,cut,ds,l,f in dev:
        dets=combine(ds,l,f,mode)
        ranked,_=rank(t['labels'],dets)
        lookup={tuple(d['box']):d['features'] for d in dets}
        for (_,b,_),idx in zip(ranked,match(ranked,.5)):
            x.append(lookup[tuple(b)])
            y.append(int(idx is not None))
    x=np.asarray(x);y=np.asarray(y)
    mean=x.mean(0);std=x.std(0).clip(.05)
    A=np.c_[np.ones(len(y)),(x-mean)/std]
    w=np.zeros(A.shape[1])
    reg=np.diag([0.]+[8.]*(len(w)-1))
    for _ in range(32):
        prob=1/(1+np.exp(-np.clip(A@w,-30,30)))
        step=np.linalg.solve(A.T@((prob*(1-prob))[:,None]*A)+reg,A.T@(prob-y)+reg@w)
        w-=step
        if np.max(abs(step))<1e-7:break
    coef=w[1:]/std
    bias=w[0]-mean@coef
    z=x@coef+bias
    keep=x[:,1]>=math.log(24)-1e-10
    ids=np.where(keep)[0]
    order=ids[np.argsort(-z[ids])]
    tp=np.cumsum(y[order]);p=tp/np.arange(1,len(tp)+1)
    valid=np.flatnonzero(p>=.95)
    check(len(valid)>0,'no operating point')
    best=max(valid,key=lambda i:(tp[i],p[i]))
    return dict(weights=coef.tolist(),bias=float(bias),cut=float(z[order[best]]),
                dev_p=float(p[best]),dev_tp=int(tp[best]),n=len(y))


def decide(data,mode,cfg):
    t,cut,ds,l,f=data
    baseline=[d for d in ds if d['score']>=cut]
    if mode=='M' or t['country'] not in TARGET:return baseline
    # Do not optimize the distant tier. Preserve small detections and avoid duplicates.
    small=[d for d in baseline if short_side(d['box'])<24]
    keep=[]
    for d in combine(ds,l,f,mode):
        if short_side(d['box'])<24:continue
        v=cfg['bias']+sum(a*b for a,b in zip(d['features'],cfg['weights']))
        if v>=cfg['cut'] and not any(iou(d['box'],e['box'])>=.48 for e in small):
            keep.append(dict(box=d['box'],score=1/(1+math.exp(-v))))
    return small+keep


def measure(t,ds):
    ranked,_=rank(t['labels'],ds)
    ids=match(ranked,.5)
    found=set(ids)
    gt=t['labels']['front']
    for band in BANDS:
        def use(b):
            size=short_side(b)
            return {'medium':24<=size<48,'near':size>=48,'combined':size>=24,'all':True}[band]
        truth=[i for i,b in enumerate(gt) if use(b)]
        pred=[idx for (_,b,_),idx in zip(ranked,ids) if use(b)]
        yield band,Counter(frames=1,gt=len(truth),tp_gt=len(found.intersection(truth)),
                           pred=len(pred),tp_pred=sum(i is not None for i in pred))


def assess(items,configs,modes=MODES,outer=None):
    table=defaultdict(Counter)
    for row in items:
        t=row[0]
        for mode in modes:
            raw=mode.rstrip('+')
            dets=decide(row,raw,configs.get(raw))
            if mode!=raw:
                rects={tuple(b):q for b,q in outer.get(t['sha'],[]) if short_side(b)>=24 and t['country'] in TARGET}
                dets=[dict(d,box=rects.get(tuple(d['box']),d['box'])) for d in dets]
            for band,v in measure(t,dets):
                for cc in [t['country'],'all']:
                    table[cc+'/'+mode+'/'+band].update(v)
    for v in table.values():
        v['p']=v['tp_pred']/v['pred'] if v['pred'] else None
        v['r']=v['tp_gt']/v['gt'] if v['gt'] else None
    return table


def main(home):
    dev=list(load(home,'calibration'))+list(load(home,'background'))
    configs={m:train(dev,m) for m in MODES[1:]}
    print('dev',[(m,v['dev_p'],v['dev_tp']) for m,v in configs.items()])
    result=dict(configs=configs,source=digest(Path(__file__)),tables={})
    for name in ('native','external','site'):
        modes=MODES+('ML+','MLF+')
        data=assess(load(home,name),configs,modes,json.loads((home/'outer.json').read_bytes()))
        result['tables'][name]=data
        for cc in ('AT','CZ','all'):
            print(name,cc,[(m,round(100*(v['p'] or 0),2),round(100*(v['r'] or 0),2)) for m in modes
                           for v in [data[cc+'/'+m+'/combined']]])
    result['inputs']={p.name:digest(p) for p in home.glob('focus-*.jsonl')}
    (home/'result.json').write_text(json.dumps(result,allow_nan=False),encoding='utf8')


if __name__=='__main__':main(Path(sys.argv[1]))
