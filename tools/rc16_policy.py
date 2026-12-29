"""Candidate comparison. The scoring functions take only detector inputs, never the annotation."""
from collections import defaultdict,Counter
import sys
import numpy as np
from rc15_accept import ROOT,read,save,local,check,scored,styled,short_side,iou,take,G,update,summarize,pr,brief,WEAK
from rc16_context import D

METHODS=('old','linear','kernel','nearest','average','mix','consensus','recover')


def probabilities(old,pool,signals,geo,classes):
    check(len(pool)==len(old)==len(signals)==len(geo),'proposal count')
    origin=np.array([s['large'] for s in old],dtype='f')
    if len(origin)==0:return {k:[] for k in METHODS}
    q=signals.reshape(len(pool),3,2)
    kernel=q.mean(2).clip(0.,1.)
    overall=kernel.mean(1)
    # More context and support across the base, large and regional passes.
    confidence=np.array([v[1] for v in pool])
    reg=np.array([v[3] for v in geo])
    support=np.array([sum(int(v[2][i]) for i in [3,11,19]) for v in pool])
    multi=(support>=2)&(confidence>.22)
    approved=np.array([classes[tuple(b)]!='Other' for b,*_ in pool])
    consensus=.48*overall+.34*origin+.12*reg+.06*confidence
    recover=np.maximum(origin,overall*.78+.12*multi+.10*approved)
    return dict(old=origin,linear=kernel[:,0],kernel=kernel[:,1],nearest=kernel[:,2],average=overall,
                mix=.5*(origin+overall),consensus=consensus,recover=recover)


def route(row,conf,labels,method,threshold):
    if method=='M' or method=='J':return row[method]
    small=[d for d in row['M'] if short_side(d[0])<24]
    if method=='old' and threshold==.64:
        out=take(row,'large',.64)
    else:
        out=small.copy()
        for value,(b,*_) in zip(conf[method],row['pool']):
            if value<threshold or any(iou(b,q)>=.48 for q,_ in small):continue
            out.append([b,float(value)])
    for b,q in row['J']:
        if labels[tuple(b)] not in WEAK or short_side(b)<24 or q<.55:continue
        ov,j=max(((iou(b,r),i)for i,(r,_) in enumerate(out)),default=(0.,-1))
        if ov<.4:out.append([b,.01*q])
        elif ov>=.60 and labels[tuple(out[j][0])]=='Other':out[j]=[b,out[j][1]]
    return out


def records(name):
    style=np.load(G/(name+'-style.npy'))
    scores=np.load(D/(name+'-scores.npy'))
    offset=0;start=0
    for row,t,sc in scored(name):
        n=len(row['boxes']);m=len(row['pool'])
        z=style[offset:offset+n]
        y=styled(sc,row['boxes'],z,'guarded')
        idx=dict(zip(map(tuple,row['boxes']),y))
        conf=probabilities(row['scores'],row['pool'],scores[start:start+m],row['geo'],idx)
        yield row,t,sc,z,idx,conf
        offset+=n;start+=m
    check(len(style)==offset and len(scores)==start,'score alignment')


def dev():
    # Freeze candidate selection before rerunning already observed AT/CZ benchmarks.
    modes=[('old',.64)]+[(m,t/100) for m in METHODS for t in range(20,92,2)]
    tables={k:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for k in modes}
    totals=Counter()
    for row,t,sc,z,idx,conf in records('cal'):
        check(t['country'] not in ('AT','CZ'),'country isolation')
        for key in tables:
            det=route(row,conf,idx,*key)
            update(t,det,idx,tables[key][t['country']],Counter())
    rows=[]
    for key,groups in tables.items():
        summary=summarize(groups)
        s=summary['all']['combined']
        a=pr(s['DETECT']);b=pr(s['BUSINESS'])
        worst=min(min(pr(data['combined']['DETECT'])[0]/95,pr(data['combined']['DETECT'])[1]/90)
                  for cc,data in summary.items() if cc!='all')
        utility=min(a[0]/95,a[1]/90)
        rows.append(dict(method=key[0],cut=key[1],p=a[0],r=a[1],sp=b[0],sr=b[1],worst=worst,
                         priority=.75*utility+.15*worst+.10*min(b[0]/95,b[1]/90)))
    rows.sort(key=lambda r:-r['priority'])
    for method in METHODS:print(next(r for r in rows if r['method']==method))
    save(D/'calibration.json',rows)


if __name__=='__main__':local();dev()
