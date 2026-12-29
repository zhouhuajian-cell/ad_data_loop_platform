from rc12_range_study import panel,choose
from rc11_metrics import rank,match,iou,short_side
from rc11_common import save,check,digest
from pathlib import Path
from collections import Counter
import sys,json

def summarize(private,name,mode):
    root=private/'rc12/range'
    params=json.loads((root/'calibrator.json').read_bytes())
    aux=json.loads((root/('aux-'+name+'.json')).read_bytes())
    totals={}
    for row,cut,preds in panel(private/'metrics',name):
        others=aux.pop(row['sha'])
        def verified(d):
            return any(t[4]>=.35 and iou(t,d['box'])>=.5 for t in others)
        picked=[d for d in preds if d['score']>=cut or (mode!='baseline' and short_side(d['box'])>=24
                and choose(d,params,cut) and verified(d))]
        gt=row['labels']
        ranked,_=rank(gt,picked)
        ids=match(ranked,.5)
        hit=set(ids)
        for k in ('all',row['country']):
            for label,low,high in [('medium',24,48),('near',48,99999),('combined',24,99999)]:
                z=totals.setdefault(k+'/'+label,Counter())
                targets={j for j,b in enumerate(gt['front'])if low<=short_side(b)<high}
                found=[j for d,j in zip(ranked,ids)if low<=short_side(d[1])<high]
                z.update(gt=len(targets),tp_gt=len(targets&hit),pred=len(found),tp_pred=sum(j is not None for j in found))
    check(not aux,'missing samples')
    for k,z in totals.items():
        z.update(p=z['tp_pred']/z['pred'] if z['pred'] else 0,r=z['tp_gt']/z['gt'] if z['gt'] else 0)
    return totals

if __name__=='__main__':
    root=Path(sys.argv[1])
    for name in sys.argv[2:]:
        result={m:summarize(root,name,m)for m in ('baseline','confirmed')}
        print(name,[(k,round(r['p']*100,2),round(r['r']*100,2)) for k,r in result['confirmed'].items()if k.startswith('all/')])
        save(root/'rc12/range'/('confirmation-'+name+'.json'),result)
