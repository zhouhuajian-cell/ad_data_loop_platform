"""Decision policy, calibration and offline acceptance. The final target panel opens only after locking."""
import sys
from rc15_fused import *

BASE={'M':('M','base'),'P':('J','RC14')}
CANDIDATES=('fusion-guard','pure-guard','context','consensus','visual','support','guarded')
EVAL={'hold':('奥捷封存实采','400 张图来自 20260527 交付批。与历史训练和验证摘要无重，缺路线标识。按原 XML 全量评分。'),
      'road':('盲审道路诊断','各国原批和补充批各 60 帧，AT2、CZ2 来自不同批次的匿名摄像头。AI 参考，仅评定位，不能作为独立人工真值。'),
      'site':('历史语义诊断','原 6666 帧。固定 RC13 原检测框，只替换分类。含此前的 9 个弱类原标。'),
      'extended':('弱类扩展诊断','另取 90 帧有弱类标注的旧图。cal 曾用于校准，extra 亦来自已见验证批。非随机样本。'),
      'auxiliary':('跨国补充验证','荷兰、瑞典、罗马尼亚各 200 帧历史交付图。单列迁移结果，不计入奥捷。')}


def styled(sc,boxes,style,rule):
    if rule not in ('context','consensus','visual','support','guarded'):
        return recognize(sc,boxes,rule)
    out=recognize(sc,boxes,'fusion-guard')
    broad=recognize(sc,boxes,'pure-guard')
    for j,b in enumerate(boxes):
        if short_side(b)<24:continue
        z=style[j];winner=CODES[int(z.argmax())]
        a=sc['extended'][j];r=sc['real'][j];c=sc['control'][j]
        p=.35*a+.35*c+.30*r
        top=CODES[int(a.argmax())]
        if rule in ('consensus','guarded'):
            if out[j]!=broad[j] and winner==broad[j] and z.max()>=.33:out[j]=broad[j]
            elif out[j]!=winner and out[j]!='Other' and winner=='Other' and z.max()>.60:out[j]='Other'
        elif rule in ('visual','support','guarded'):
            g=.7*p+.3*np.clip(z,0,1)
            proposal=CODES[int(g.argmax())]
            if g.max()>=.44 and (proposal==winner or g.max()>.64):
                if out[j] not in SPEED or proposal not in SPEED:out[j]=proposal
            elif z.max()>.65 and winner=='Other':out[j]='Other'
        # Appearance and shape are evaluated independently of a sign's country or name.
        if out[j] in WEAK:out[j]='Other'
        ratio=(b[2]-b[0])/(b[3]-b[1])
        if ratio>=1.12 and z[CODES.index(CI)]>=.23 and max(a[CODES.index(CI)],c[CODES.index(CI)])>=.30:
            out[j]=CI
        elif .55<=ratio<=1.50 and top==BI and a.max()>=.55 and z[CODES.index(BI)]>=.10:
            out[j]=BI
        elif .55<=ratio<=1.50 and top==PE and a.max()>=.55 and (z[CODES.index(PE)]>=.12 or min(sc['weak0'][j,10],sc['weak1'][j,10])>=.52):
            out[j]=PE
        if rule=='guarded':
            city=CODES.index(CI)
            strong=max(r[city],c[city],a[city])
            context=max(sc['weak0'][j,5],sc['weak1'][j,5])
            if out[j]==CI:out[j]='Other'
            if ratio>=1.15 and ((z[city]>.45 and strong>.50) or
                    (z[city]>.27 and strong>.35 and context>.65 and ratio<2.40)):
                out[j]=CI
            if out[j]==PE and min(sc['weak0'][j,10],sc['weak1'][j,10])<.30:out[j]='Other'
        if rule=='support' and out[j] in WEAK and winner!=out[j]:out[j]='Other'
    return out


def run(split,options,cut):
    styles=np.load(G/(split+'-style.npy'))
    groups={m:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for m in options}
    counts={m:defaultdict(Counter)for m in options}
    results=defaultdict(list);offset=0
    inputs=datasets(split) if split=='site' else scored(split)
    for row,t,sc in inputs:
        boxes=row['boxes']
        emb=styles[offset:offset+len(boxes)];offset+=len(boxes)
        cc=t.get('subset',row['country'])
        if split=='extended':cc+='-cal' if t['calibration'] else '-extra'
        memo={};dets={}
        for m,(det,sem) in options.items():
            if split=='site' and det not in ('M','J'):det='J'
            if det not in dets:
                ds=take(row,det,cut)
                if det not in ('M','J'):
                    # Common weak-category rescue computed from pixels before any labels are read.
                    ids=dict(zip(map(tuple,boxes),styled(sc,boxes,emb,'guarded')))
                    ds=ds.copy()
                    for b,q in row['J']:
                        if ids[tuple(b)] not in WEAK or short_side(b)<24 or q<.55:continue
                        ov,j=max(((iou(b,r),i)for i,(r,_) in enumerate(ds)),default=(0.,-1))
                        if ov<.40:ds.append([b,.01*q])
                        elif ov>=.60 and ids[tuple(ds[j][0])]=='Other':ds[j]=[b,ds[j][1]]
                dets[det]=ds
            if sem not in memo:
                assigned=['untyped']*len(boxes) if split=='road' else styled(sc,boxes,emb,sem)
                memo[sem]=dict(zip(map(tuple,boxes),assigned))
            detlist=dets[det];mapping=memo[sem]
            update(t,detlist,mapping,groups[m][cc],counts[m][cc])
            if split=='site':
                for b,k,*_ in t['gt']:
                    if k not in WEAK or short_side(b)<24:continue
                    ov,code=max([(iou(b,y),mapping[tuple(y)]) for y,p in detlist]+[(0.,'missed')])
                    results[m].append([row['sha'],b,k,code if ov>=.5 else 'missed'])
    check(offset==len(styles),'complete')
    data={k:summarize(v)for k,v in groups.items()}
    for m,table in data.items():
        for cc,group in table.items():
            for k in ('DETECT','BUSINESS','RARE','WARN'):
                check(group['all'][k]['tp_gt']==group['all'][k]['tp_pred'],'full count')
                check(group['combined'][k]['gt']==data['M'][cc]['combined'][k]['gt'],'denominator')
    return dict(data=data,counts=counts,weak=results)


def choice():
    bench=read(G/'bench.json')
    best=max(bench,key=lambda x:x['metric'])
    return best['name'][:-2],int(best['name'][-2:])/100


def calibrate():
    method,cut=choice()
    for split in ('cal','extended','site'):
        r=run(split,dict(BASE,**{m:(method,m) for m in CANDIDATES}),cut)
        print(split)
        for k,z in r['data'].items():
            v=z['all']['combined']
            print(k,brief(v['BUSINESS']),brief(v['WARN']),[(v[n]['tp_gt'],v[n]['pred']) for n in sorted(WEAK)])
        save(ROOT/('protected-'+split+'.json'),r)


def lock(arm):
    check(arm in CANDIDATES,'route')
    method,cut=choice()
    files=['giant/params.npz','giant/bench.json','giant/visual-head.npz','detail/detectors.npz',
           'locked/manifest.json','code/rc15_accept.py','code/rc15_measure.py','code/rc15_fused.py','code/rc15_choose.py',
           'code/routes.json','code/road-review.json','euro/candidate.pt','weak/weak.pt','weak/second.pt']
    for split in ['hold','road','auxiliary']:
        files+=['cache/'+split+'/'+x for x in ('verified.json','extended.json','index.json')]
        files+=['giant/'+split+'-style.npy','euro/'+split+'.json']
    for extra in ['code/rc15_rank.py','code/rc15_route.py','code/rc15_predictions.py','code/rc15_joint.py',
                  'code/rc15_weak_pair.py','code/rc15_weak.py','real/selected.json','code/rc15_choose.py']:
        if (ROOT/extra).exists():files.append(extra)
    for k in ('hold','road','auxiliary'):
        for name in ['giant/'+k+'.npy','detail/'+k+'-crop.npy','detail/'+k+'-wide.npy','visual/'+k+'.npy',
                     'visual/real-'+k+'.npz','cache/'+k+'/eval.npz','cache/'+k+'/extended.npz']:files.append(name)
    conf=dict(approach=arm,method=method,cut=cut,pins={f:sha((ROOT/f).read_bytes())for f in files})
    save(ROOT/'candidate-lock.json',conf)
    print('locked',arm,method,cut,sha((ROOT/'candidate-lock.json').read_bytes()))


def acceptance(pin):
    f=ROOT/'candidate-lock.json'
    check(sha(f.read_bytes())==pin,'lock')
    h=read(f)
    for name,p in h['pins'].items():check(sha((ROOT/name).read_bytes())==p,'drift '+name)
    method=h['method']
    modes=dict(M='RC10M + SignNet',P='RC13 + RC14-P 语义',candidate='RC15 联合候选',
               control='原训练样本对照',real='新增 84 张自采',extended='自采与外部裁图',seek='宽松弱类候选')
    opts=dict(BASE,candidate=(method,h['approach']),control=(method,'control'),real=(method,'real'),
              extended=(method,'extended'),seek=(method,'legacy-seek'))
    panels={}
    for split,(label,note) in EVAL.items():
        p=ROOT/('evaluation-'+split+'.json')
        key=opts if split!='road' else {k:opts[k]for k in ('M','P','candidate')}
        saved=run(split,key,h['cut'])
        save(p,saved)
        panels[split]=dict(title=label,note=note,**saved)
        for cc,v in saved['data']['candidate'].items():
            print(split,cc,'M -> candidate',*[brief(saved['data'][k][cc]['combined'][z]) for k in ('M','candidate') for z in ('DETECT','BUSINESS')])
    save(ROOT/'result.json',dict(taxonomy=TAX,modes=modes,panels=panels,lock=pin))
    print('result',sha((ROOT/'result.json').read_bytes()))


if __name__=='__main__':
    local()
    {'calibrate':calibrate,'lock':lock,'acceptance':acceptance}[sys.argv[1]](*sys.argv[2:])
