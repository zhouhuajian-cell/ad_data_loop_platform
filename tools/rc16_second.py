"""Fixed rescue-only pass. Rank without ground truth; tune on the four non-target countries."""
from rc16_policy import *
from rc16_eval import measurements,preserve
from rc15_measure import FIELDS,BIZ


def evidence(row,s,conf,idx,verification):
    loc={tuple(b):i for i,b in enumerate(row['boxes'])}
    X=[]
    for n,(b,q,z)in enumerate(row['pool']):
        j=loc[tuple(b)]
        v=verification[j]
        # The visual head and k-nearest-neighbor vote come from train-only crops.
        support=sum(z[k]>0 for k in (3,11,19))
        a=float(np.mean(v[:3]).clip(0,1));knn=float(v[-1])
        front=.8*a+.2*knn
        strength=row['scores'][n]['large']
        kernel=conf['kernel'][n]
        committee=.35*kernel+.25*strength+.4*front
        v1=.32*kernel+.17*q+.41*front+.10*float(support>=2)
        q2=.30*kernel+.15*q+.35*front+.10*row['geo'][n][3]+.10*float(support>=2)
        second=.75*front+.20*float(support>=2)+.05*float(idx[tuple(b)]!='Other')
        X.append([committee,v1,q2,second,front])
    return np.array(X).reshape(-1,5)


def supplement(row,o,x,policy):
    result=list(o)
    for j in np.argsort(-x[:,policy['column']]):
        p=x[j,policy['column']]
        if p<policy['cut']:continue
        b=row['pool'][j][0]
        if any(iou(b,a)>=.45 for a,_ in result):continue
        # Preserve original matching even when an extra has higher visual support.
        result.append([b,float(.001+p*.002)])
    return result


def select():
    cand={(k,t/100):Counter() for k in range(5) for t in range(30,96,2)}
    offset=0;checks=np.load(D/'cal-verify.npy')
    for row,t,s,z,idx,conf in records('cal'):
        n=len(row['boxes']);x=evidence(row,s,conf,idx,checks[offset:offset+n]);offset+=n
        old=route(row,conf,idx,'old',.64)
        hits,false=measurements(old,t)
        for (k,v),cnt in cand.items():
            final=supplement(row,old,x,dict(column=k,cut=v))
            if len(final)==len(old):continue
            h,fp=measurements(final,t)
            check(hits.keys()<=h.keys(),'lost prior match')
            extra=[i for i in h if i not in hits and short_side(t['gt'][i][0])>=24]
            cnt['added']+=len(final)-len(old)
            cnt['gain']+=len(extra)
            cnt['wrong']+=len(fp)-len(false)
            cnt['business']+=sum(t['gt'][i][1] in BIZ for i in extra)
    check(offset==len(checks),'coverage')
    def pick(rate):
        eligible=[(key,v)for key,v in cand.items() if v['gain']>=12 and v['gain']>=rate*(v['gain']+v['wrong'])]
        if not eligible:return None
        (k,t),v=max(eligible,key=lambda a:(a[1]['gain'],a[1]['business'],-a[1]['wrong']))
        return dict(column=k,cut=t,dev=v,rate=rate)
    for label in (.90,.80,.65,.5,.4):print(label,pick(label))
    rule={'careful':next((pick(z)for z in (.90,.80,.65,.50,.4) if pick(z)),None),
          'more':pick(.5),'queue':pick(.4)}
    check(all(rule.values()),'unsupported operating point')
    save(D/'rescue-cuts.json',rule)


if __name__=='__main__':local();select()
