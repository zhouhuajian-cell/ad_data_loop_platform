"""Development comparison before confirmatory testing. All scores computed in float before rounding."""
from rc15_rank import *
from rc15_measure import WEAK
from rc15_freeze import TARGET
import hashlib
CAB=ROOT/'euro'
BI='E_SIGN_BICYCLE_STREET_END'
CI='E_SIGN_CITY_LIMIT'
PE='E_SIGN_PEDESTRIAN_ZONE_END'


def adjust(q,s):
    # q from development-only visual verification. s is best agreement-weighted regional box.
    return expit(math.log(max(1e-6,q)/max(1e-6,1-q))+.55*math.log((s+.05)/(1.05-s)))


def revise(row,region):
    h=[]
    for b,*p in row['rank']:
        linked=[(iou(b,v[:4]),v[4]) for v in region]
        hit=max([conf*min(1.,ov/.68) for ov,conf in linked if ov>=.4]+[0])
        h.append([b,float(np.mean(p)),float(adjust(float(np.mean(p)),hit)),hit])
    row['geo']=h


def route(row,mode,threshold):
    if mode in ('M','J'):return row[mode]
    small=[r for r in row['M'] if short_side(r[0])<24]
    keep=[]
    for b,a,d,s in row['geo']:
        if short_side(b)<24:continue
        if mode=='mix':p=(a+d)/2
        elif mode=='dual':p=d
        elif mode=='plain':p=a
        else:raise ValueError(mode)
        if p>=threshold and all(iou(b,r)<.48 for r,_ in small):keep.append([b,p])
    return small+keep


def recognize(s,boxes,arm):
    sys.path.insert(0,str(ROOT/'weak')) if str(ROOT/'weak') not in sys.path else None
    from rc15_weak_pair import decide_pair,LABELS
    if arm in ('base','RC14','speed'):return labels(s,arm,boxes)
    if arm in ('control','real','extended'):return labels(s,arm+':0.5',boxes)
    fallback=labels(s,'speed',boxes)
    result=[]
    for i,b in enumerate(boxes):
        prev=fallback[i]
        if short_side(b)<24:
            result.append(prev);continue
        a=s['base'][i];z=s['extended'][i];r=s['real'][i];c=s['control'][i]
        v=(z+r+c)/3
        ext=CODES[z.argmax()]
        pred=CODES[v.argmax()]
        w0,w1=s['weak0'][i],s['weak1'][i]
        # All non-target classes remain eligible for the original recognition route.
        if arm.startswith('fusion'):
            v=.20*a+.10*s['whole'][i]+.70*v
            pred=CODES[v.argmax()]
            if v.max()<.46:pred='Other'
        elif arm.startswith('pure'):
            if v.max()<.50:pred='Other'
        elif arm.startswith('legacy'):pred=prev
        else:raise ValueError(arm)
        pred,_=decide_pair(pred,min(1.,float(v.max())),w0,w1,'paired_speed')
        if arm.endswith('guard'):
            if pred in WEAK:pred='Other'
            # Prefer independent context votes, and require unambiguous image shape.
            qr=(b[2]-b[0])/(b[3]-b[1])
            if .55<=qr<=1.45 and ext==BI and z.max()>=.55 and max(w0[8],w1[8])+.2*float(s['probe'][i,CODES.index(BI)])>=.10:
                pred=BI
            elif .58<=qr<=1.50 and ext==PE and z.max()>=.55 and min(w0[10],w1[10])>=.45:
                pred=PE
            elif qr>=1.12 and z[CODES.index(CI)]>=.33 and c[CODES.index(CI)]>=.33 and max(w0[5],w1[5])>=.60:
                pred=CI
        elif arm.endswith('seek'):
            if ext in WEAK and z.max()>=.5:pred=ext
            elif max(w0[5],w1[5])>=.60 and min(c[CODES.index(CI)],z[CODES.index(CI)])>=.33:pred=CI
        result.append(pred)
    return result


def setup_rows(split):
    if split=='site':return datasets(split)
    weights=dict(np.load(PATH/'detectors.npz'))
    return apply_rank(streams(split),weights)


def calibrated():
    region=read(CAB/'cal.json')
    metrics=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))))
    for row,t,s in setup_rows('cal'):
        revise(row,region[row['sha']])
        cc=t['country'];boxes=row['boxes']
        sem=dict(zip(map(tuple,boxes),recognize(s,boxes,'fusion-guard')))
        for m in ('plain','mix','dual'):
            for cut in range(35,91,5):
                d=route(row,m,cut/100)
                update(t,d,sem,metrics[m+str(cut)][cc],Counter())
    selection=[]
    for name,groups in metrics.items():
        v=summarize(groups)['all']['combined']
        loc=pr(v['DETECT']);biz=pr(v['BUSINESS'])
        obj=min(loc[0]/95,loc[1]/90)
        selection.append(dict(name=name,loc=loc,biz=biz,objective=obj))
    print('calibration')
    for prefix in ('plain','mix','dual'):
        print(max((r for r in selection if r['name'].startswith(prefix)),key=lambda r:r['objective']))
    save(ROOT/'rank-comparison.json',selection)
    return max(selection,key=lambda r:r['objective'])['name']


def compare(split,options):
    groups={k:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for k in options}
    acct={k:defaultdict(Counter) for k in options}
    region=read(CAB/(split+'.json')) if split!='site' and any(k not in ('J','M') for k,_,_ in options.values()) else None
    pairs=defaultdict(lambda:defaultdict(list))
    for row,t,s in setup_rows(split):
        if region is not None:revise(row,region[row['sha']])
        cc=t.get('subset',row['country'])
        if split=='extended':cc+='-cal' if t['calibration'] else '-extra'
        boxes=row['boxes']
        codes={}
        for key,(method,cut,arm) in options.items():
            det=route(row,method,cut)
            if arm not in codes:
                lab=['untyped']*len(boxes) if split=='road' else recognize(s,boxes,arm)
                codes[arm]=dict(zip(map(tuple,boxes),lab))
            update(t,det,codes[arm],groups[key][cc],acct[key][cc])
            if split=='site' and key in ('M','P','candidate','seek','extended','control','real','guard'):
                for b,k,*_ in t['gt']:
                    if k not in WEAK or short_side(b)<24:continue
                    ov,code=max([(iou(b,a),codes[arm][tuple(a)]) for a,q in det]+[(0,'missed')])
                    pairs[key][k].append(dict(sha=row['sha'],box=b,pred=code if ov>=.5 else 'missed',iou=ov))
    return dict(data={k:summarize(v)for k,v in groups.items()},counts=acct,pairs=pairs,options=options)


def dev():
    local()
    winner=calibrated()
    mode=winner[:-2];cut=int(winner[-2:])/100
    for split in ('cal','extended','site'):
        opts={'M':('M',0,'base'),'P':('J',0,'RC14')}
        opts.update({k:('J' if split!='cal' else mode,cut,v)for k,v in
                    [('control','control'),('real','real'),('extended','extended'),
                     ('guard','legacy-guard'),('seek','legacy-seek'),('fusion','fusion-guard'),('pure','pure-guard')]})
        data=compare(split,opts)
        save(ROOT/('routes-'+split+'.json'),data)
        for k,v in data['data'].items():
            c=v['all']['combined']
            print(split,k,brief(c['BUSINESS']),brief(c['WARN']),[(c[x]['tp_gt'],c[x]['gt'],c[x]['tp_pred'],c[x]['pred']) for x in sorted(WEAK)])


if __name__=='__main__':dev()
