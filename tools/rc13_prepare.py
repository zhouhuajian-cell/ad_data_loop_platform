"""Generate frame-indexed inspection lists after development fitting. No labels in outer input."""
import sys,json
from pathlib import Path
from rc13_eval import load,train,decide,iou,short_side,TARGET,MODES


def prepare(home):
    dev=list(load(home,'calibration'))+list(load(home,'background'))
    cfg={m:train(dev,m) for m in MODES[1:]}
    boxes={}
    missing=[]
    for name in ('native','external','site'):
        for row in load(home,name,name!='site'):
            t,_,ds,l,f=row
            if t['country'] not in TARGET:continue
            boxes[t['sha']]=sorted({tuple(d['box']) for m in ('M','ML','MLF') for d in
                                    decide(row,m,cfg.get(m)) if 20<=short_side(d['box'])<=200})
            if name=='site':continue
            pool=[b['box'] for b in ds+l]+[b[:4]for b in f]
            for b in t['labels']['front']:
                if short_side(b)<24:continue
                best=max([iou(b,h)for h in pool]or[0])
                if best<.5:missing.append([name,t['country'],t['sha'],b,round(best,3)])
    for name,obj in [('boxes',boxes),('uncovered',missing)]:
        p=home/(name+'.json')
        data=json.dumps(obj).encode()
        if p.exists():
            if p.read_bytes()!=data:raise ValueError(name+' drift')
        else:
            with p.open('xb') as stream:stream.write(data)
    print('verified',len(boxes),len(missing))


if __name__=='__main__':prepare(Path(sys.argv[1]))
