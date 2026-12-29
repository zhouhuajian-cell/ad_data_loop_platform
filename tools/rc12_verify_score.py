"""Check recovered in-domain detector boxes with a frozen weak crop verifier."""
import json,sys
from pathlib import Path
from collections import Counter
from rc11_common import save,check
from rc11_metrics import rank,match,short_side
from rc12_range_study import choose,panel

def count(root,name):
    db=json.loads((root/'verify'/f'{name}.json').read_bytes())
    selected=json.loads((root/'range/calibrator.json').read_bytes())
    groups={}
    for row,cut,dets in panel(root.parent/'metrics',name):
        scores={tuple(b):s for b,s in db.pop(row['sha'])}
        for mode in ('reference','high_support','with_veto'):
            keep=[]
            for d in dets:
                accept=d['score']>=cut
                if mode!='reference' and short_side(d['box'])>=24 and d['score']>=.001:
                    confidence=scores[tuple(d['box'])]
                    if confidence>=.9 and choose(d,selected,cut):accept=True
                    if mode=='with_veto' and confidence<.05:accept=False
                if accept:keep.append(d)
            pred,_=rank(row['labels'],keep)
            indices=match(pred,.5)
            for key,left,right in [('medium',24,48),('near',48,100000),('combined',24,100000)]:
                gt={k for k,t in enumerate(row['labels']['front']) if left<=short_side(t)<right}
                top=[a for a,d in zip(indices,pred)if left<=short_side(d[1])<right]
                totals=dict(gt=len(gt),tp_gt=len(gt&set(indices)),pred=len(top),tp_pred=sum(a!=None for a in top))
                for group in ['all',row['country']]:
                    groups.setdefault(group+'/'+mode+'/'+key,Counter()).update(totals)
    check(not db,'coverage')
    return groups

if __name__=='__main__':
    root=Path(sys.argv[1])
    for name in sys.argv[2:]:
        result=count(root,name)
        save(root/'verify'/('result-'+name+'.json'),result)
        for key,r in result.items():
            if key.startswith('all/') and key.endswith('/combined'):
                print(name,key,round(r['tp_pred']/r['pred']*100,2),round(r['tp_gt']/r['gt']*100,2))
