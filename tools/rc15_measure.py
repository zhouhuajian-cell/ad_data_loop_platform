"""Audit joint detection/semantics without applying a second cut to the RC13 branch."""
import json,gzip,sys,math
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from rc11_metrics import rank,match,iou,short_side
from rc15_freeze import ROOT,SIGN,M,read,save,sha,local,check
from rc15_samples import WEAK

TAX=read(ROOT/'code/rc12_36.json')['classes'] if (ROOT/'code/rc12_36.json').exists() else read(Path(__file__).resolve().parents[1]/'configs/tsr/rc12_36.json')['classes']
CODES=[c['code'] for c in TAX]
BIZ=set(CODES)-{'Other','Hard_recog'}
WARN={k for k in BIZ if k.lower().startswith('warning')}
SPEED={'max_speed','non_speed','E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE','E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL'}
ALL='all'
FIELDS=['gt','tp_gt','pred','tp_pred','located']


def datasets(split):
    d=ROOT/'cache'/split
    idx=read(d/'index.json')
    pin=read(d/'verified.json')
    check(sha((d/'eval.npz').read_bytes())==pin['digest'],'scores changed')
    scores=dict(np.load(d/'eval.npz'))
    if (d/'extended.json').exists():
        check(sha((d/'extended.npz').read_bytes())==read(d/'extended.json')['digest'],'extra score drift')
        scores.update(dict(np.load(d/'extended.npz')))
    vis=ROOT/'visual'/('real-'+split+'.npz')
    if vis.exists():scores.update(dict(np.load(vis)))
    for pred in (['real','control','extended'] if 'extended1501' in scores else ['real','control']):
        scores[pred]=np.mean([scores[pred+str(i)]for i in range(1501,1504)],axis=0)
    check(all(len(z)==pin['count'] for z in scores.values()),'sample count')
    if split=='site':
        truth=json.loads(gzip.decompress((SIGN/'joint14/val-geometry.gz').read_bytes()))['rows']
        old={r['sha']:r['labels']['ignore'] for r in map(json.loads,(M/'tsr-recovery-rc8-20261227/panels1/site.jsonl').read_bytes().splitlines())}
        gold={r['sha']:dict(country=r['country'],gt=truth[r['sha']],ignore=old[r['sha']])for r in idx}
    elif split=='road':
        blob=(ROOT/'code/road-review.json').read_bytes()
        check(sha(blob)=='574e040422feb6372601041cef800e24e2291b9d1612095622076803bfdb2716','review changed')
        gold={t['sha']:dict(gt=[[b,'untyped',None] for b in t['front']],ignore=t['ignore'],country=t['subset'][:2],subset=t['subset'])for t in json.loads(blob)}
    else:
        p=ROOT/'locked'/(split+'.json')
        if split!='extended':check(sha(p.read_bytes())==read(ROOT/'locked/manifest.json')[split]['gt'],'ground truth drift')
        gold={t['sha']:t for t in read(p)}
    ptr=0
    for row in idx:
        t=gold.pop(row['sha']);n=len(row['boxes'])
        check(t['country']==row['country'],'countries')
        yield row,t,{k:v[ptr:ptr+n]for k,v in scores.items()}
        ptr+=n
    check(ptr==pin['count'] and not gold,'incomplete')


def labels(sc,mode,boxes):
    sys.path.insert(0,str(ROOT/'weak')) if str(ROOT/'weak') not in sys.path else None
    from rc15_weak_pair import decide_pair
    pred=[]
    for i,b in enumerate(boxes):
        a=sc['base'][i];f=sc['whole'][i]
        orig=CODES[a.argmax()];alt=CODES[f.argmax()]
        p=orig
        if mode!='base' and (orig in WARN or alt in WARN):
            p=alt if alt==orig or f.max()>=.90 else 'Other'
        if mode not in ('base','RC14') and short_side(b)>=24:
            w0,w1=sc['weak0'][i],sc['weak1'][i]
            p,_=decide_pair(p,min(1.,float(a.max())),w0,w1,'paired_speed')
            if mode!='speed':
                route,threshold=mode.split(':')
                if route=='blend':
                    z=.35*sc['real'][i]+.35*sc['extended'][i]+.3*sc['control'][i]
                elif route=='ensemble':
                    z=.5*sc['real'][i]+.5*sc['control'][i]
                else:
                    z=sc[route[4:] if route.startswith('full') else route][i]
                c=CODES[z.argmax()]
                if route in ('blend','ensemble') or route.startswith('full'):
                    p=c if z.max()>=float(threshold) else 'Other'
                elif c in WEAK and z.max()>=float(threshold):p=c
                elif p in WEAK and c!=p and z.max()>=.85:p=c
        pred.append(p)
    return pred


def band(b):
    s=short_side(b)
    return ('all',) if s<24 else ('all','combined','near' if s>=48 else 'medium')


def update(t,det,labelmap,tab,account):
    gt=t['gt']
    keys={tuple(b):v for b,v in det}
    check(len(keys)==len(det),'duplicate prediction')
    ranked,_=rank(dict(front=[g[0] for g in gt],ignore=t['ignore']),[dict(box=b,score=float(v)) for b,v in det])
    assignment=match(ranked,.5)
    found={}
    for (s,b,_),i in zip(ranked,assignment):
        c=labelmap[tuple(b)]
        if i is not None:found[i]=c
        for size in band(b):
            a=tab[size]['DETECT']
            a['pred']+=1;a['tp_pred']+=int(i is not None)
            if c!='untyped':
                v=tab[size][c]
                v['pred']+=1;v['tp_pred']+=int(i is not None and gt[i][1]==c)
    for i,(b,c,*_) in enumerate(gt):
        for size in band(b):
            a=tab[size]['DETECT']
            a['gt']+=1;a['tp_gt']+=int(i in found);a['located']+=int(i in found)
            if c!='untyped':
                q=tab[size][c]
                q['gt']+=1;q['tp_gt']+=int(found.get(i)==c);q['located']+=int(i in found)
        if short_side(b)>=24 and c in BIZ and found.get(i)!=c:
            account[c+' -> '+found.get(i,'missed')]+=1
    if not any(short_side(g[0])>=24 for g in gt):
        account['empty24']+=1
        account['empty24_hit']+=int(any(short_side(b)>=24 for _,b,_ in ranked))
    account['frames']+=1


def summarize(groups):
    keys=['DETECT']+CODES
    result={}
    for cc in list(groups)+[ALL]:
        table=result[cc]={}
        for size in ('medium','near','combined','all'):
            by=table[size]={}
            for k in keys:
                v=Counter()
                for c,q in groups.items():
                    if cc==ALL or c==cc:v.update(q[size][k])
                by[k]={f:v[f] for f in FIELDS}
            for k,cs in [('BUSINESS',BIZ),('WARN',WARN),('RARE',WEAK),('SPEED',SPEED)]:
                by[k]={f:sum(by[c][f]for c in cs) for f in FIELDS}
    return result


def pr(c):
    return [100*c[k]/c[f] if c[f] else None for k,f in [('tp_pred','pred'),('tp_gt','gt')]]


def brief(c):
    return '/'.join('NA' if x is None else '%.2f'%x for x in pr(c))


def measure(split,routes,make=None):
    modes={m:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for m in routes}
    counts={m:defaultdict(Counter) for m in routes}
    for row,t,scores in datasets(split):
        boxes=row['boxes']
        coords=[tuple(b) for b in boxes]
        cc=t.get('subset',row['country'])
        if split=='extended':cc+='-cal' if t['calibration'] else '-extra'
        if split=='site' and cc not in ('AT','CZ'):row['J']=row['M']
        for mode,(det,sem) in routes.items():
            ds=row[det] if det in row else make(row,scores,det)
            if split=='road':cls=['untyped']*len(boxes)
            else:cls=labels(scores,sem,boxes)
            update(t,ds,dict(zip(coords,cls)),modes[mode][cc],counts[mode][cc])
    return dict(data={k:summarize(v)for k,v in modes.items()},counts=counts)


if __name__=='__main__':
    local()
    routes={'M':('M','base'),'P':('J','RC14'),'S':('J','speed')}
    for tag in ('control','real'):
        for v in (.25,.5,.7,.85,.95):
            routes[tag+str(v)]=('J',tag+':'+str(v))
    for split in sys.argv[1:]:
        check(split in ('transfer','cal','extended','site'),'development only')
        results=measure(split,routes)
        save(ROOT/(split+'-eval.json'),results)
        for m,t in results['data'].items():
            c=t['all']['combined']
            print(split,m,*(brief(c[k])for k in ('DETECT','BUSINESS','RARE')),
                  *[(c[k]['tp_gt'],c[k]['gt'],c[k]['tp_pred'],c[k]['pred'])for k in sorted(WEAK)])
