"""Versioned, offline retrieval. A priority score is not a detection probability."""
import sys,os,json,contextlib,argparse,re,heapq
from pathlib import Path
import numpy as np
from train import V,restore,group
from heads import predict
sys.path.insert(0,'/data/avsynth/state/visual-country-v1/code')
from shared import VER,connect,checkpath,stamp

def retrieve(version,cc,k,exclude=(),variants=('selected',)):
    if not re.fullmatch('[a-f0-9]{16}',version) or not 1<=k<=200:raise ValueError('arguments')
    meta,w=restore(V/version,VER)
    cats=meta['manifest']['protocol']['classes']
    ranks={(v,c):{} for v in variants for c in cats}
    count=0;seen=set();excluded=set(exclude)
    with contextlib.closing(connect(cc)) as db:
        db.execute('begin')
        cur=db.execute('select sha,path,segment,stamp,vector from frames where vector is not null order by id')
        while True:
            rows=cur.fetchmany(512)
            if not rows:break
            batch=[]
            for h,p,s,st,b in rows:
                checkpath(p)
                if group(s) in excluded or h in seen:continue
                seen.add(h);batch.append((h,p,s,st,b))
            if not batch:continue
            x=np.stack([np.frombuffer(a[-1],dtype='<f2') for a in batch])
            if x.shape[1]!=1152:raise ValueError('encoder dimension')
            count+=len(batch)
            for v in variants:
                scores=predict(x,w,meta['variants'].index(v))
                for j,c in enumerate(cats):
                    table=ranks[v,c]
                    for sc,(h,p,seg,st,_) in zip(scores[:,j],batch):
                        g=group(seg)
                        if g not in table or sc>table[g][0]:table[g]=(float(sc),h,p,seg,st)
    result=[]
    for (v,c),table in ranks.items():
        n=0
        for sc,h,p,seg,st in sorted(table.values(),reverse=True):
            try:
                if stamp(p)!=st:continue
            except OSError:continue
            n+=1
            result.append(dict(version=version,country=cc,category=c,variant=v,rank=n,score=sc,sha=h,path=p,segment=seg))
            if n>=k:break
    return count,result
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('version');ap.add_argument('country');ap.add_argument('-k',type=int,default=5)
    a=ap.parse_args()
    count,rows=retrieve(a.version,a.country,a.k)
    print(json.dumps(dict(covered=count,hits=rows),ensure_ascii=False))
