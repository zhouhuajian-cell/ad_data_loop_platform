"""Evaluate fixed routes on calibration; the old site split is diagnostic only."""
from collections import Counter,defaultdict
from pathlib import Path
import hashlib, json, os, sys

import numpy as np
from rc16_release import ROOT as WORK, CLASSES, score, load, decide, supported, refine, WEIGHT
from rc15_accept import (ROOT, G, BIZ, WEAK, read, styled, match, rank, scored, datasets, take,
                         update, summarize, short_side, iou, brief)


def evaluate(split,probe=False):
    if split not in ('cal','site'):raise ValueError('not a development split')
    frames=datasets(split) if split=='site' else scored(split)
    images=np.load(ROOT/'cache'/split/'crop.npy',mmap_mode='r')
    emb=np.load(G/(split+'-style.npy'))
    model=load(WORK/'release.pt',WEIGHT)
    out=score(images,model)
    table={key:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for key in ['base','proposed']}
    tally=Counter()
    extra=Counter()
    traces=[]
    pointer=0
    for row,t,sc in frames:
        cc=row['country']
        boxes=row['boxes']
        pos=slice(pointer,pointer+len(boxes));pointer+=len(boxes)
        before=styled(sc,boxes,emb[pos],'guarded')
        after=[decide(b,k,p) if probe else supported(b,k,p,x,y) for b,k,p,x,y in zip(boxes,before,out[pos],sc['weak0'],sc['weak1'])]
        if any(x!=y for x,y in zip(before,after)):
            if refine(row,sc,emb[pos],before,images[pos],probe=probe)!=after:raise ValueError('refine parity')
        a=dict(zip(map(tuple,boxes),before))
        b=dict(zip(map(tuple,boxes),after))
        ds=row['J'] if split=='site' else take(row,'large',.64)
        if split!='site':
            for box,q in row['J']:
                if a[tuple(box)] not in WEAK or short_side(box)<24 or q<.55:continue
                ov,j=max(((iou(box,r),i)for i,(r,_) in enumerate(ds)),default=(0.,-1))
                if ov<.40:ds.append([box,.01*q])
                elif ov>=.60 and a[tuple(ds[j][0])]=='Other':ds[j]=[box,ds[j][1]]
        update(t,ds,a,table['base'][cc],Counter())
        update(t,ds,b,table['proposed'][cc],Counter())
        gt=t['gt']
        ranked,_=rank(dict(front=[q[0] for q in gt],ignore=t['ignore']),[dict(box=b,score=s)for b,s in ds])
        for (_,box,_),idx in zip(ranked,match(ranked,.5)):
            pred=b[tuple(box)];orig=a[tuple(box)]
            if pred==orig:continue
            actual=gt[idx][1] if idx is not None else '-'
            kind='corrected' if pred==actual else 'lost' if actual in BIZ and actual==orig else 'false'
            tally[kind]+=1;extra[(cc,actual,orig,pred)]+=1
            traces.append(dict(country=cc,gt=actual,source=orig,proposed=pred,outcome=kind,
                               confidence=float(out[pos][boxes.index(box)].max())))
    if pointer!=len(images) or pointer!=len(emb):raise ValueError('alignment')
    data={k:summarize(t) for k,t in table.items()}
    print(split,tally,extra.most_common(10))
    for k in data:
        g=data[k]['all']['combined']
        print(k,brief(g['BUSINESS']),[(c,g[c]['gt'],g[c]['tp_gt'],g[c]['tp_pred'],g[c]['pred'])for c in CLASSES[1:]])
    if split=='site':
        ref=read(ROOT/'evaluation-site.json')['data']['candidate']['all']['combined']
    else:ref=read(ROOT/'protected-cal.json')['data']['guarded']['all']['combined']
    if data['base']['all']['combined']!=ref:raise ValueError('base mismatch')
    return dict(data=data,tally=tally,traces=traces)


if __name__=='__main__':
    import torch
    if Path.cwd()!=WORK or WORK.resolve()!=WORK:raise ValueError('directory')
    os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:3]);torch.set_num_threads(3)
    torch.set_num_interop_threads(1)
    os.umask(0o077)
    probe='probe' in sys.argv
    for split in ('cal','site'):
        stats=evaluate(split,probe)
        with (WORK/(split+('' if probe else '-supported')+'.json')).open('x')as f:json.dump(stats,f,sort_keys=True,allow_nan=False)
