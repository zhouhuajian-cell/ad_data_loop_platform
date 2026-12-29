"""Freeze detections before classification. Never use labels to propose additional boxes."""
import gzip,hashlib,json,sys
from pathlib import Path
from rc13_eval import load,decide,iou,short_side,check,digest


def prepare(home):
    prev=home.parent/'rc13'
    cfg=json.loads((prev/'result.json').read_bytes())
    for f,pin in cfg['inputs'].items():
        check(digest(prev/f)==pin,'detection snapshot drift')
    outer=json.loads((prev/'outer.json').read_bytes())
    blob=gzip.decompress((home/'auxiliary.gz').read_bytes())
    check(hashlib.sha256(blob).hexdigest()=='8ae57ef1c8655216800d53455d25a8c5dea2c9fc3e43fa6dd5dc78336dfb219b','auxiliary')
    aux=json.loads(blob)
    count=0
    with gzip.open(home/'inputs.gz','xt',encoding='utf8') as stream:
        for row in load(prev,'site'):
            t,_,ds,l,f=row
            cc=t['country'];sid=t['sha']
            mode={'AT':'MLF','CZ':'ML'}.get(cc,'M')
            base=decide(row,'M',None)
            joint=decide(row,mode,cfg['configs'].get(mode))
            rects={tuple(b):q for b,q in outer.get(sid,[]) if short_side(b)>=24 and cc=='AT'}
            def pack(items,rect):
                return [[rect.get(tuple(d['box']),d['box']),d['score']] for d in items]
            m=pack(base,{})
            j=pack(joint,rects)
            pool=[(d['box'],d['source']['detection'],'M') for d in ds]
            pool.extend((h['box'],h['detection'],'L') for h in l)
            pool.extend((b[:4],b[4],'F') for b in f)
            pool.extend(([round(x) for x in b[:4]],b[4],'A') for b in aux.pop(sid))
            extras=[]
            for b,s,k in sorted(pool,key=lambda h:-h[1]):
                if short_side(b)<24 or s<.04 or any(iou(b,q)>.38 for q,_ in j):continue
                if any(iou(b,q)>.45 for q,_,_ in extras):continue
                votes=len({source for q,prob,source in pool if prob>=.04 and iou(b,q)>=.50})
                if votes>=2 or s>=.20:
                    extras.append([b,s,votes])
            print(json.dumps([sid,cc,m,j,extras],separators=(',',':')),file=stream)
            count+=1
    check(not aux and count==6666,'coverage')
    print(count,digest(home/'inputs.gz'))


if __name__=='__main__':prepare(Path(sys.argv[1]))
