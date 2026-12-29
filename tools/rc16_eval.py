"""Locked RC16 regression on archived frames. No automatic release action."""
from rc16_policy import *
from rc15_accept import EVAL, TAX, sha, datasets, CODES, rank, match, BIZ
from rc15_measure import FIELDS
from pathlib import Path

MODES={'M':'RC10M + SignNet','P':'RC15','candidate':'RC16 复核','extra':'RC16 扩充训练',
       'recall':'保留原框并补检','low':'仅降阈值至 0.22','release':'复核加解除类实验'}
SPLITS=('hold','road','auxiliary','extended','site')
LOCK=D/'policy.json'


def manifest():
    files=[D/'calibration.json',ROOT/'candidate-lock.json',ROOT/'result.json',ROOT/'code/road-review.json',
           ROOT/'rare16/rc16_rare.py',ROOT/'release16/rc16_release.py',ROOT/'release16/release.pt']
    files+=[ROOT/'code'/k for k in ['rc16_context.py','rc16_rank.py','rc16_refit.py','rc16_policy.py','rc16_eval.py']]
    for name in SPLITS:
        if name!='site':files+=[D/(name+'-scores.npy'),D/(name+'-refit.npy')]
        files+=[ROOT/'cache'/name/'index.json',G/(name+'-style.npy')]
    return {str(f.relative_to(ROOT)):sha(f.read_bytes()) for f in files}


def lock():
    choice=read(D/'calibration.json')[0]
    check(choice['method']=='kernel' and choice['cut']==.54,'unexpected winner')
    check(sha((ROOT/'result.json').read_bytes())=='6ff9d69a033775a7f8140085930138b6541f636fb0e661e52bdf0857a2f89561','rc15 digest')
    save(LOCK,dict(method='kernel',cut=.54,seed=16,hashes=manifest(),priority='cal',release=False))
    print(sha(LOCK.read_bytes()))


def measurements(det,t):
    ranked,_=rank({'front':[v[0]for v in t['gt']],'ignore':t['ignore']},
                  [dict(box=b,score=float(q))for b,q in det])
    ids=match(ranked,.5)
    return {i:tuple(b) for (_,b,_),i in zip(ranked,ids) if i is not None},[b for (_,b,_),i in zip(ranked,ids)if i is None and short_side(b)>=24]


def preserve(old,new):
    saved=old.copy()
    for b,s in new:
        if all(iou(b,q)<.45 for q,_ in saved):saved.append([b,.001+s*.003])
    return saved


def replay(split,cfg):
    import rc16_rare,rc16_release
    raw=read(ROOT/'result.json')['panels'][split]
    modes=list(MODES)
    if split=='site':modes=['M','P','candidate','release']
    if split=='road':modes.remove('release')
    statistics={m:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for m in modes}
    qty={m:defaultdict(Counter)for m in modes}
    changes={m:defaultdict(Counter)for m in modes}
    evidence=[]
    images=np.load(ROOT/'cache'/split/'crop.npy',mmap_mode='r')
    style=np.load(G/(split+'-style.npy'),mmap_mode='r')
    if split!='site':refit=np.load(D/(split+'-refit.npy'))
    ix=ptr=0
    def cache():
        for row,t,s in datasets('site'):
            z=style[ix:ix+len(row['boxes'])]
            a=styled(s,row['boxes'],z,'guarded')
            yield row,t,s,z,dict(zip(map(tuple,row['boxes']),a)),{}
    for row,t,s,z,labels,conf in cache() if split=='site' else records(split):
        cc=t.get('subset',row['country'])
        if split=='extended':cc+='-cal' if t['calibration'] else '-extra'
        boxes=row['boxes'];keys=list(map(tuple,boxes))
        im=images[ix:ix+len(boxes)]
        before=[labels[k]for k in keys]
        clean=rc16_rare.refine(row,s,z,before,im)
        revised=rc16_release.refine(row,s,z,clean,im) if 'release' in modes else clean
        ix+=len(boxes)
        if split=='site':
            ds={'M':row['M'],'P':row['J'],'candidate':row['J'],'release':row['J']}
        else:
            size=len(row['pool'])
            conf['refit']=refit[ptr:ptr+size].mean(1).clip(0.,1.)
            ptr+=size
            old=route(row,conf,labels,'old',.64)
            focus=route(row,conf,labels,cfg['method'],cfg['cut'])
            ds={'M':row['M'],'P':old,'candidate':focus,'extra':route(row,conf,labels,'refit',cfg['cut']),
                'recall':preserve(old,focus),'low':route(row,conf,labels,'old',.22),'release':focus}
        current=dict(zip(keys,clean));release=dict(zip(keys,revised))
        maps={'P':labels,'M':dict(zip(keys,[CODES[v.argmax()]for v in s['base']])),'release':release,'low':labels}
        results={}
        for m in modes:
            out=ds[m];prob=maps.get(m,current)
            if split=='road':prob={k:'untyped'for k in keys}
            update(t,out,prob,statistics[m][cc],qty[m][cc])
            hits,fp=measurements(out,t)
            results[m]=(hits,fp,prob)
        prev=results['P'][0]
        for i,(b,code,*rest)in enumerate(t['gt']):
            if short_side(b)<24:continue
            cand=[(float(q['large']),a)for (a,*_),q in zip(row.get('pool',[]),row.get('scores',[])) if iou(a,b)>=.5]
            oldok=i in prev and labels[prev[i]]==code
            rec=dict(sha=row['sha'],cc=cc,index=i,truth=code,box=b,old=i in prev,match={})
            if cand:
                rec.update(best=max(cand)[0],candidates=len(cand),short_only=all(short_side(a)<24 for _,a in cand))
            for m,(hits,fp,pred)in results.items():
                c=changes[m][cc]
                if i in prev and i not in hits:c['lost']+=1
                if i not in prev and i in hits:c['gain']+=1
                if i not in prev and cand:
                    c['denied']+=1
                    c['recovered']+=int(i in hits)
                    c['business_recovered']+=int(i in hits and code in BIZ)
                    c['business_correct']+=int(i in hits and code in BIZ and pred[hits[i]]==code)
                if code in BIZ:
                    good=i in hits and pred[hits[i]]==code
                    c['sem_gain']+=int(good and not oldok)
                    c['sem_loss']+=int(oldok and not good)
                rec['match'][m]=[list(hits[i]),pred[hits[i]]] if i in hits else None
            if split=='hold' or code in WEAK:evidence.append(rec)
        for m,(hits,fp,pred)in results.items():
            changes[m][cc]['fp']+=len(fp)
    check(ix==len(images)==len(style),'complete')
    if split!='site':check(ptr==len(refit),'rank coverage')
    data={m:summarize(dic) for m,dic in statistics.items()}
    for m,k in [('P','candidate'),('M','M')]:
        check(data[m]==raw['data'][k],split+' '+m+' drift')
    for cc,stat in data['P'].items():
        for m in data:
            for fam in ('DETECT','BUSINESS','RARE','WARN'):
                v=data[m][cc]['combined'][fam]
                check(v['gt']==stat['combined'][fam]['gt'],'ground truth')
                if cc=='all':continue
                a=stat['combined'][fam];diff=v['tp_gt']-a['tp_gt'];r=changes[m][cc]
                if fam=='DETECT':check(diff==r['gain']-r['lost'],'detection attribution')
                if fam=='BUSINESS':check(diff==r['sem_gain']-r['sem_loss'],'classification attribution')
            if m in ('P','candidate','extra','release'):
                print(split,cc,m,*[brief(data[m][cc]['combined'][k])for k in ['DETECT','BUSINESS','RARE']])
    if split=='hold':
        check(sum(r['denied']for r in changes['P'].values())==93,'93 count drift')
    title,note=EVAL[split]
    save(D/(split+'-trace.json'),evidence)
    return dict(title=title,note=note,data=data,counts=qty,changes=changes)


def main(key):
    import torch
    torch.set_num_threads(2)
    sys.path[:0]=[str(ROOT/'rare16'),str(ROOT/'release16')]
    cfg=read(LOCK)
    check(sha(LOCK.read_bytes())==key and cfg['hashes']==manifest(),'lock')
    panels={}
    for split in SPLITS:
        panels[split]=replay(split,cfg)
        save(D/(split+'-panel.json'),panels[split])
    save(D/'report.json',dict(taxonomy=TAX,modes=MODES,panels=panels,lock=key))
    print('report',sha((D/'report.json').read_bytes()))


if __name__=='__main__':
    local()
    if sys.argv[1]=='lock':lock()
    else:main(sys.argv[1])
