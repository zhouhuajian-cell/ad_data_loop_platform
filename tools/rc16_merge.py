"""Replay the monotone supplement and combine it with signed, archived result counts."""
from rc16_second import *
from rc15_accept import datasets,CODES,BIZ
from rc15_fused import apply_rank,PATH,matrix,revise,CAB,expit
from rc16_night import inputs
from rc15_freeze import sha
import sys,json

ARMS={'careful':'视觉补检 · 保守','more':'视觉补检 · 平衡','queue':'视觉补检 · 扩展'}
PIN='2ba40d053a9ffdefe17e4fc716ff2e4562f35821f7a3ac8b3c8c50eef9e512fa'


def night():
    a=dict(np.load(PATH/'detectors.npz'));b=dict(np.load(G/'params.npz'))
    euro=read(CAB/'fresh.json')
    style=np.load(G/'fresh-style.npy')
    scores=np.load(D/'fresh-scores.npy')
    off=ptr=0
    extra=np.load(D/'fresh-verify.npy')
    methods={**ARMS,'M':'M','P':'P','candidate':'candidate','low':'low'}
    counts={k:defaultdict(Counter)for k in methods}
    groups={k:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for k in methods}
    decisions={r['sha']:r['decisions'] for r in read(D/'fresh-results.json')}
    for row,_,s in apply_rank(inputs(),a):
        revise(row,euro[row['sha']])
        row['scores']=[]
        if row['pool']:
            X=(matrix(row,s)-b['mean'])/b['scale'];W=b['weights']
            probs=expit(X@W[:,:-1].T+W[:,-1])
            row['scores']=[dict(large=float(p.mean()))for p in probs]
        n=len(row['boxes']);m=len(row['pool'])
        idx=dict(zip(map(tuple,row['boxes']),styled(s,row['boxes'],style[off:off+n],'guarded')))
        conf=probabilities(row['scores'],row['pool'],scores[ptr:ptr+m],row['geo'],idx)
        info=evidence(row,s,conf,idx,extra[off:off+n])
        off+=n;ptr+=m
        ds=decisions[row['sha']]
        for k in methods:
            out=supplement(row,ds['P'],info,read(D/'rescue-cuts.json')[k]) if k in ARMS else ds[k]
            update(dict(gt=[],ignore=[]),out,{b:'untyped'for b in idx},groups[k]['CZ'],counts[k]['CZ'])
    return dict(title='捷克新抽夜景 · 单一静止场景',note='仅作困难负例，60 帧高度相关，没有正面牌原标。不能估算召回率。',data={m:summarize(v)for m,v in groups.items()},counts=counts,changes={})


def evaluate(name,panels):
    import rc16_rare
    panel=panels[name]
    imgs=np.load(ROOT/'cache'/name/'crop.npy',mmap_mode='r')
    estimates=np.load(D/(name+'-verify.npy'))
    offset=0
    groups={k:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for k in ARMS}
    counts={k:defaultdict(Counter)for k in ARMS}
    changes={k:defaultdict(Counter)for k in ARMS}
    policy=read(D/'rescue-cuts.json')
    trace=read(D/(name+'-trace.json'))
    ix={(t['sha'],t['index']):t for t in trace}
    for row,t,s,z,idx,conf in records(name):
        cc=t.get('subset',row['country'])
        if name=='extended':cc+='-cal' if t['calibration'] else '-extra'
        n=len(row['boxes'])
        X=evidence(row,s,conf,idx,estimates[offset:offset+n])
        cls=rc16_rare.refine(row,s,z,list(idx.values()),imgs[offset:offset+n])
        pred=dict(zip(idx,cls)) if name!='road' else {k:'untyped'for k in idx}
        offset+=n
        old=route(row,conf,idx,'old',.64)
        before,_=measurements(old,t)
        for arm in ARMS:
            det=supplement(row,old,X,policy[arm])
            update(t,det,pred,groups[arm][cc],counts[arm][cc])
            h,fp=measurements(det,t)
            check(before.keys()<=h.keys(),'original match lost')
            val=changes[arm][cc]
            val['fp']+=len(fp)
            val['lost']+=0
            for i,(b,code,*_)in enumerate(t['gt']):
                if short_side(b)<24:continue
                key=row['sha'],i
                val['gain']+=int(i in h and i not in before)
                if key in ix:
                    item=ix[key]
                    check(item['old']==(i in before),'identity')
                    item['match'][arm]=[list(h[i]),pred[h[i]]] if i in h else None
                    if not item['old'] and 'best' in item:
                        val['denied']+=1;val['recovered']+=int(i in h)
                        val['business_recovered']+=int(i in h and code in BIZ)
                        val['business_correct']+=int(i in h and code in BIZ and pred[h[i]]==code)
                if code in BIZ:
                    was=i in before and idx[before[i]]==code
                    now=i in h and pred[h[i]]==code
                    val['sem_gain']+=int(now and not was)
                    val['sem_loss']+=int(was and not now)
    check(len(imgs)==len(estimates)==offset,'coverage')
    if name=='hold':save(D/'combined-trace.json',trace)
    for arm in ARMS:
        panel['data'][arm]=summarize(groups[arm])
        panel['changes'][arm]=changes[arm]
        panel['counts'][arm]=counts[arm]
        for cc,r in changes[arm].items():
            before=panel['data']['P'][cc]['combined']
            after=panel['data'][arm][cc]['combined']
            check(after['DETECT']['tp_gt']-before['DETECT']['tp_gt']==r['gain'],'match drift')
            check(after['BUSINESS']['tp_gt']-before['BUSINESS']['tp_gt']==r['sem_gain']-r['sem_loss'],'semantic drift')
            print(name,arm,cc,brief(after['DETECT']),brief(after['BUSINESS']),dict(r))


def main():
    local()
    sys.path.insert(0,str(ROOT/'rare16'))
    check(sha((D/'report.json').read_bytes())==PIN,'RC16 baseline')
    out=read(D/'report.json')
    out['modes'].update(ARMS)
    for split in ('hold','road','extended','auxiliary'):evaluate(split,out['panels'])
    out['panels']['fresh']=night()
    out['panels']['hold'].update(title='奥捷历史回归 · 400 帧',note='RC15 已分析过此批。未用于 RC16 训练和阈值选择，不能当新独立验收。')
    out['panels']['site'].update(note='固定历史 RC13 检测框，仅比较语义复核。三类共 9 个中近景原标。')
    save(D/'combined.json',out)
    print('finished',sha((D/'combined.json').read_bytes()))


if __name__=='__main__':main()
