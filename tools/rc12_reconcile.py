"""Attach detached image-only model outputs, demoting disagreement without overwriting evidence."""
import json
from pathlib import Path
from rc11_common import save, check, digest

def reconcile(root):
    def data(path):
        return json.loads((root/path).read_bytes())
    prediction=data('signnet/ro30.json')
    check(prediction['weight']==digest(root/'signnet/final.pt'),'checkpoint')
    labels=data('semantics.json')
    by={r['frame_id']:r for r in prediction['rows']}
    check(len(by)==len(labels['rows'])==len(prediction['rows'])==30,'coverage')
    for r in labels['rows']:
        out=by.pop(r['frame_id'])
        check(out['render_sha256']==r['render_sha256'],'render drift')
        notes=[]
        for a,b in [('source','original'),('render','rendered')]:
            pred=out[a]
            old=r[b]
            old['signnet']=pred
            # Crossing family agreement does not prove the exact regulatory code.
            if old['kind']=='crosswalk':
                if pred['code']!='Warning_SideWalk':
                    notes.append('过街图案与模型候选类别不一致')
            elif old['kind']=='speed_limit' and (pred['code']!='max_speed' or pred['number']!=old['value']):
                notes.append('速度数字或类别存在分歧')
        r['before_signnet']=r['decision']
        if notes and r['decision']!='conflict':
            r['decision']='uncertain'
            r['reason']='，'.join(notes)
    from collections import Counter
    labels['counts']=dict(Counter(r['decision']for r in labels['rows']))
    labels.update(signnet_weight=prediction['weight'],source_review=digest(root/'semantics.json'))
    save(root/'semantics-v2.json',labels)
    print(labels['counts'])

if __name__=='__main__':
    import sys
    reconcile(Path(sys.argv[1]))
