"""Diagnostic replay only. No checkpoint, hyperparameter or threshold fitting occurs here."""
import gzip
import json
import sys
import time
from collections import defaultdict, Counter
from pathlib import Path

import numpy as np
import torch

from rc15_weak_data import A,SRC,OUT,LABELS,check,check_host,digest,edge
from rc15_weak import Expert,commit_label,tensors


def iou(a,b):
    x,y,r,t=a
    l,u,w,v=b
    area=max(0,min(r,w)-max(l,x))*max(0,min(t,v)-max(u,y))
    return area/((r-x)*(t-y)+(w-l)*(v-u)-area)


def match(front,dets):
    hit=set()
    for box,score in sorted(dets,key=lambda p:-p[1]):
        if score<.001:
            continue
        overlap,k=max([(iou(box,v[0]),-n) for n,v in enumerate(front) if n not in hit]+[(0,0)])
        if overlap>=.5:
            hit.add(-k)
            yield box,-k
        else:
            yield box,None


def checked_arrays():
    pins={'inputs.gz':'8b4ac3702c833ee5fc06deacb8df1d11e992f50e2fd7bab158a1d11898e604eb',
          'classes.gz':'00ddc552937d753234cf511a9b3e96379f6ab74d67c8cfb03822646efb089837',
          'whole.gz':'d7a4fee7fa2dfad3086a2506683c3d9145417d466447bdf71d892ee9ea496cba',
          'confidence.npy':'3c4ebcd540a5226a3580a2b2f6ffb3b12db1b66518046524ab99f5dda2f44150',
          'views.npy':'656f432fa245963458b8acddaf2363084d1447c508085adb58a103046bcfb7f4',
          'val-geometry.gz':'bc6dd5dc5ccd20827f1b876f50f9e59c36c8e47517fe10a804f0825f4256f4a3'}
    for path,pin in pins.items():
        check(digest(A/path)==pin,'input '+path)
    base=np.frombuffer(gzip.decompress((A/'classes.gz').read_bytes()),np.uint8).reshape(-1,5)
    extra=np.frombuffer(gzip.decompress((A/'whole.gz').read_bytes()),np.uint8).reshape(-1,3)
    conf=np.load(A/'confidence.npy')
    raw=np.load(A/'views.npy')[:,0]
    check(np.array_equal(raw.argmax(1),base[:,0]),'base argmax')
    check(len(base)==len(extra)==len(conf)==43930,'class coverage')
    return base,extra,conf,raw.max(1)


def assignments():
    classes=json.loads((SRC/'sign/run/done.json').read_bytes())['codes']
    truth=json.loads(gzip.decompress((A/'val-geometry.gz').read_bytes()))['rows']
    base,extra,conf,original=checked_arrays()
    n=0
    for sid,cc,m,j,e in map(json.loads,gzip.open(A/'inputs.gz')):
        front=truth[sid]
        boxes=list(dict.fromkeys(tuple(b[0]) for b in m+j+e))
        lookup={b:n+i for i,b in enumerate(boxes)}
        n+=len(boxes)
        rows=[]
        for b,k in match(front,j):
            i=lookup[tuple(b)]
            a=classes[base[i,0]]
            c=classes[extra[i,0]]
            q=a
            p=float(original[i])
            if a.lower().startswith('warning') or c.lower().startswith('warning'):
                q=c if a==c or conf[i]>=.90 else 'Other'
                p=float(conf[i]) if q==c else 0.
            rows.append((b,q,p,k))
        yield sid,cc,front,rows
    check(n==43930,'proposal count')


def predict(path,weight_sha):
    expert=Expert(path,weight_sha)
    arr=np.load(OUT/'eval.npy',mmap_mode='r')
    meta=json.loads((OUT/'eval.json').read_bytes())
    check(len(meta)==len(arr),'eval views')
    scores=[]
    with torch.inference_mode():
        for n in range(0,len(meta),128):
            z=expert.model(tensors(arr[n:n+128].copy())).softmax(1)
            scores.append(z.numpy())
    result=np.concatenate(scores)
    check(np.isfinite(result).all(),'scores')
    return {(r['sha'],tuple(r['box'])):prob for r,prob in zip(meta,result)}


def report(probs,modes,chooser=commit_label,pair=None):
    data={m:defaultdict(lambda:defaultdict(Counter)) for m in modes}
    errors={m:Counter()for m in modes}
    changes={m:Counter()for m in modes}
    for sid,cc,gt,rows in assignments():
        for mode in modes:
            groups=[data[mode][c] for c in ('all',cc)]
            for box,target,_ in gt:
                if edge(box)>=24:
                    for g in groups:g[target]['gt']+=1
            for box,orig,p,k in rows:
                code=orig
                if mode!='base' and edge(box)>=24 and orig in LABELS:
                    z=probs[(sid,tuple(box))]
                    if pair is not None:
                        code,reason=pair(orig,p,z[0],z[1],mode)
                    else:
                        i,l=np.argsort(-z)[:2]
                        code,reason=chooser(orig,LABELS[i],float(z[i]),p,float(z[l]),mode)
                target=gt[k][1] if k is not None else None
                if code!=orig:
                    changes[mode]['changed']+=1
                    key='gain' if code==target else ('loss' if orig==target else 'different_error')
                    changes[mode][key]+=1
                    errors[mode][f'{key} {orig}->{code}']+=1
                for g in groups:
                    if edge(box)>=24:
                        g[code]['pred']+=1
                        g[code]['tp_pred']+=int(code==target)
                    if k is not None and edge(gt[k][0])>=24:
                        g[target]['located']+=1
                        g[target]['tp_gt']+=int(code==target)
    for mode in modes:
        for cc,table in data[mode].items():
            total=sum([v for k,v in table.items() if k not in ('Other','Hard_recog')],Counter())
            table['TOTAL']=total
            for k,v in table.items():
                v['p']=v['tp_pred']/v['pred'] if v['pred'] else None
                v['r']=v['tp_gt']/v['gt'] if v['gt'] else None
    a=data['base']['all']['TOTAL']
    check([a[k] for k in ['gt','located','tp_gt','pred','tp_pred']]==[8466,8035,7554,8270,7626],'RC14-P baseline')
    return dict(data=data,changes=changes,errors=errors)


def main():
    check_host()
    torch.set_num_threads(3)
    torch.set_num_interop_threads(1)
    weights=OUT/'weak.pt'
    pin=digest(weights)
    start=time.monotonic()
    probs=predict(weights,pin)
    print('inference',len(probs),round(time.monotonic()-start,1))
    results=report(probs,['base','speed','conservative','explore'])
    results.update(weights=pin)
    with (OUT/'eval-summary.json').open('x') as f:json.dump(results,f,allow_nan=False)
    for mode in results['data']:
        print(mode,results['data'][mode]['all']['TOTAL'],results['changes'][mode])
        print(dict(results['errors'][mode].most_common(10)))
    print('done',digest(OUT/'eval-summary.json'))


if __name__=='__main__':
    main()
