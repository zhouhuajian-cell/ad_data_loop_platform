"""Recompute per-frame matching and both sides of size-binned class precision/recall."""
from collections import Counter,defaultdict
import gzip,json,sys
from pathlib import Path
import numpy as np
from rc11_common import check,digest,verified
from rc11_metrics import rank,match,short_side,pinned,PANEL_SHA
from rc14_report import metrics

MODES={'M':'RC10M + SignNet','J':'RC13 + SignNet','W':'J + 警告牌补检',
       'A':'J + 专项分类融合','V':'J + 三视图分类','T':'补检 + 三视图与专项融合'}
FIELDS=('gt','pred','tp_gt','tp_pred','located')


def bands(b):
    edge=short_side(b)
    return ('all',) if edge<24 else ('all','combined','near' if edge>=48 else 'medium')


def classify(mode,m,j,e,scores,codes):
    # Classification of main boxes is independent of presence of labels.
    col={'M':0,'J':0,'W':0,'A':3,'V':1,'T':4,'F':5,'B':6,'C':7,'H':5,'Q':5,'S':0,'P':0,'K':0,'R':0}[mode]
    dets=[dict(box=b,score=s) for b,s in (m if mode in ('M','Q','R') else j)]
    pred={tuple(d['box']):codes[scores[tuple(d['box'])][col]] for d in dets}
    if mode in ('S','P','K','R'):
        for b,k in pred.items():
            alt=codes[scores[b][5]]
            if k.lower().startswith('warning') or alt.lower().startswith('warning'):
                if mode=='S' or alt==k or scores[b][8]>=(95 if mode=='K' else 90):
                    pred[b]=alt
                else:
                    pred[b]='Other'
    if mode in ('W','T','C','H'):
        for box,s,_ in e:
            z=scores[tuple(box)]
            k=codes[z[1]]
            if z[2] and k.lower().startswith('warning'):
                # Preserve base assignment. RC13 scores exceed this range.
                dets.append(dict(box=box,score=.001+.001*s))
                pred[tuple(box)]=k
    return dets,pred


def count(gt,ignore,dets,pred,table,errors):
    ranked,_=rank(dict(front=[g[0] for g in gt],ignore=ignore),dets)
    ids=match(ranked,.50)
    assigned={}
    for (_,b,_),idx in zip(ranked,ids):
        code=pred[tuple(b)]
        if idx is not None:assigned[idx]=code
        for band in bands(b):
            cell=table[band][code]
            cell['pred']+=1
            cell['tp_pred']+=int(idx is not None and gt[idx][1]==code)
    found=set()
    for i,(b,code,_) in enumerate(gt):
        answer=assigned.get(i)
        for band in bands(b):
            cell=table[band][code]
            cell['gt']+=1
            cell['located']+=int(answer is not None)
            cell['tp_gt']+=int(answer==code)
        if short_side(b)>=24 and code not in ('Other','Hard_recog'):
            if answer==code:found.add(i)
            else:errors[code+' -> '+(answer or 'missed')]+=1
    return found


def empty():
    return defaultdict(lambda:defaultdict(Counter))


def combine(parts):
    return {k:sum(p[k] for p in parts) for k in FIELDS}


def summarize(tables,codes):
    data={}
    biz=[c for c in codes if c not in ('Other','Hard_recog')]
    for mode,groups in tables.items():
        data[mode]={}
        for cc in list(groups)+['all']:
            d=data[mode][cc]={}
            for band in ('medium','near','combined','all'):
                d[band]={k:combine([g[band][k] for c,g in groups.items() if cc in ('all',c)]) for k in codes}
                for key,ks in [('BUSINESS',biz),('WARN',[k for k in biz if k.lower().startswith('warning')])]:
                    d[band][key]=combine([d[band][k] for k in ks])
    return data


def validate(data,ref):
    for cc,g in ref['group'].items():
        for b in ('medium','near'):
            cell=data['M'][cc][b]['BUSINESS']
            check(all(cell[k]==g[b][k] for k in FIELDS),'baseline '+cc+b)
    for c,v in ref['classes'].items():
        cell=data['M']['all']['combined'][c]
        check([cell[k] for k in ('gt','located','tp_gt')]==[v[k] for k in ('gt','located','correct')],c)
    for mode,t in data.items():
        for cc,group in t.items():
            check(group['all']['BUSINESS']['tp_gt']==group['all']['BUSINESS']['tp_pred'],'matching')
            check(group['combined']['BUSINESS']['gt']==data['M'][cc]['combined']['BUSINESS']['gt'],'gt')
            if mode=='J' and cc not in ('AT','CZ','all'):check(group==data['M'][cc],'other country drift')
            if mode in ('A','V'):check(group['combined']['BUSINESS']['located']==data['J'][cc]['combined']['BUSINESS']['located'],'unchanged boxes')


def main(home,stage='original'):
    check(stage in ('original','geometry','repair','precision'),'stage')
    modes=dict(MODES)
    if stage in ('repair','precision'):
        modes.update(F='J + 完整牌面专项',B='J + 完整牌面融合',C='补检 + 完整牌面三视图融合',H='补检 + 完整牌面专项',Q='RC10M + 完整牌面专项',S='RC13 + 仅纠正警告相关类别')
    pins={'inputs.gz':'8b4ac3702c833ee5fc06deacb8df1d11e992f50e2fd7bab158a1d11898e604eb',
          'truth.gz':'2a21a1c5903a354c1bf64bd45abd95258f602e6dc3424e99bf1430505b2e9ce5',
          'classes.gz':'00ddc552937d753234cf511a9b3e96379f6ab74d67c8cfb03822646efb089837'}
    for name,pin in pins.items():check(digest(home/name)==pin,name+' drift')
    src=Path.home()/'ADLoop/platform/数据交付/TSR-20261229/signnet'
    ref=json.loads(verified(src/'bands.json','17b988525c847306df269aca09aa613bbe2d6153bbc5296bcdc6c6fdfa3cc710'))
    taxonomy=json.loads(verified(src/'report.json',ref['reference']))['taxonomy']
    codes=[x['code'] for x in taxonomy]
    p=home.parent/'metrics/panels1'
    stamp=pinned(p/'panels.json',PANEL_SHA)
    frames={t['sha']:t for t in map(json.loads,verified(p/'site.jsonl',stamp['panels']['site']).splitlines())}
    truth=json.loads(gzip.decompress((home/'truth.gz').read_bytes()))
    z=np.frombuffer(gzip.decompress((home/'classes.gz').read_bytes()),dtype=np.uint8).reshape(-1,5)
    check(len(frames)==len(truth)==6666 and z.max()<36,'snapshot')
    if stage!='original':
        raw=gzip.decompress(verified(home/'val-geometry.gz','bc6dd5dc5ccd20827f1b876f50f9e59c36c8e47517fe10a804f0825f4256f4a3'))
        revised=json.loads(raw)['rows']
        for sid,items in truth.items():
            cnt=Counter(t[1] for t in revised[sid])
            diff=cnt.copy()
            diff.subtract(t[1] for t in items)
            check(all(v==0 or (k=='Other' and v>=0) for k,v in diff.items()),'business label drift')
        truth={s:revised[s] for s in truth}
    if stage in ('repair','precision'):
        fix=np.frombuffer(gzip.decompress(verified(home/'whole.gz','d7a4fee7fa2dfad3086a2506683c3d9145417d466447bdf71d892ee9ea496cba')),dtype=np.uint8).reshape(-1,3)
        check(fix.max()<36 and len(fix)==len(z),'repair scores')
        z=np.hstack([z,fix])
    if stage=='precision':
        check(digest(home/'confidence.npy')=='3c4ebcd540a5226a3580a2b2f6ffb3b12db1b66518046524ab99f5dda2f44150','score drift')
        prob=np.load(home/'confidence.npy')
        check(len(prob)==len(z) and np.isfinite(prob).all(),'confidence')
        gate=np.where(prob>=.95,95,np.where(prob>=.9,90,0)).astype(np.uint8)
        z=np.c_[z,gate]
        modes.update(P='RC13 + 警告分歧 0.90',K='RC13 + 警告分歧 0.95',R='RC10M + 警告分歧 0.90')
    cursor=0
    tables={m:defaultdict(empty) for m in modes}
    changes={m:defaultdict(Counter) for m in modes}
    errors={m:Counter() for m in modes}
    pairs=defaultdict(Counter)
    for sid,cc,m,j,e in map(json.loads,gzip.open(home/'inputs.gz')):
        frame=frames.pop(sid);gt=truth.pop(sid)
        check(cc==frame['country'],'country drift')
        boxes=list(dict.fromkeys(tuple(r[0]) for r in m+j+e))
        scores=dict(zip(boxes,z[cursor:cursor+len(boxes)]))
        cursor+=len(boxes)
        for mode in modes:
            dets,pred=classify(mode,m,j,e,scores,codes)
            found=count(gt,frame['labels']['ignore'],dets,pred,tables[mode][cc],errors[mode])
            group=(cc,frame.get('group') or sid)
            if mode=='M':
                base=found
                for i,(box,k,_) in enumerate(gt):
                    if short_side(box)>=24 and k not in ('Other','Hard_recog'):
                        pairs[group]['n']+=1
                        pairs[group]['nw']+=int(k.lower().startswith('warning'))
            pairs[group][mode]+=len(found)-len(base)
            pairs[group][mode+'w']+=sum(gt[i][1].lower().startswith('warning') for i in found)-sum(gt[i][1].lower().startswith('warning') for i in base)
            changes[mode][cc].update(gained=len(found-base),lost=len(base-found))
    check(cursor==len(z) and not frames and not truth,'alignment')
    data=summarize(tables,codes)
    if stage=='original':validate(data,ref)
    else:
        prev=json.loads((home/'summary.json').read_bytes())['data']
        for mode in modes:
            for cc,g in data[mode].items():
                check(g['all']['BUSINESS']['gt']==prev['M'][cc]['all']['BUSINESS']['gt'],'GT drift')
                check(g['all']['BUSINESS']['tp_pred']==g['all']['BUSINESS']['tp_gt'],'one-to-one')
                if mode=='J' and cc not in ('all','AT','CZ'):
                    check(g==data['M'][cc],'route drift')
        if stage in ('repair','precision'):
            controlled=json.loads((home/('geometry.json' if stage=='repair' else 'repair.json')).read_bytes())['data']
            check(all(data[m]==controlled[m] for m in controlled),'control drift')
    countries=['all','AT','CZ','BR','DE','RU','SK','TH','RO','ID']
    # Country-stratified paired resampling, keeping adjacent frames in a group together.
    rng=np.random.default_rng(1401)
    keys=['n','nw']+list(modes)+[m+'w' for m in modes]
    boot=np.zeros((2000,len(keys)))
    sizes={}
    for cc in sorted({key[0] for key in pairs}):
        x=np.array([[v[k] for k in keys] for g,v in pairs.items() if g[0]==cc])
        sizes[cc]=len(x)
        for start in range(0,2000,100):
            boot[start:start+100]+=x[rng.integers(len(x),size=(100,len(x)))].sum(axis=1)
    ci={m:np.percentile(100*boot[:,keys.index(m)]/boot[:,int(m.endswith('w'))],[2.5,97.5]).tolist() for m in keys[2:]}
    result=dict(groups=sizes,ci=ci,taxonomy=taxonomy,countries=countries,modes=modes,data=data,changes=changes,errors=errors,
                sha={f:digest(home/f) for f in ('inputs.gz','truth.gz','classes.gz')})
    for m in modes:
        for k in ('BUSINESS','WARN'):
            v=metrics(data[m]['all']['combined'][k])
            print(m,k,round(v['p'],2),round(v['r'],2),v['tg'],v['gt'],v['missed'],v['wrong'])
    (home/('summary.json' if stage=='original' else stage+'.json')).write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf8')


if __name__=='__main__':main(Path(sys.argv[1]),*sys.argv[2:])
