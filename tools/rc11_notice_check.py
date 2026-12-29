"""Cross-check the passive notice adapter on the complete fixed set."""
import json
from pathlib import Path
import sys
import hashlib
import copy
from collections import Counter
import cv2
import numpy as np

from rc11_common import verified,check,save,digest
from rc11_render_audit import EVIDENCE,PACKAGE,ALTERNATE
from tsr_ro_notice import annotate


def replay(home,out):
    root=home/'platform/数据交付'
    p=home/'rc11-private/truth/final/evidence.jsonl'
    items=list(map(json.loads,verified(p,EVIDENCE).splitlines()))
    check(len(items)==1060,'source count')
    summary={}
    details=[]
    for variant in ('main','alternate'):
        rows=hits=contexts=0
        flags=Counter()
        for r in items:
            if variant=='alternate' and not r['alternate']:
                continue
            name=r['frame_id']+'.jpg'
            if variant=='alternate':
                frame=r['alternate']
                src=root/'RO-890de4a3-语义复核'/ALTERNATE/name
            else:
                frame=r
                src=root/'RO-890de4a3-P1'/PACKAGE/name
            raw=verified(root/'RO-890de4a3-P2-原标回流/images'/name,r['frame_id'])
            jpeg=verified(src,frame['render_sha256'])
            im=cv2.imdecode(np.frombuffer(jpeg,np.uint8),cv2.IMREAD_COLOR)
            before=hashlib.sha256(im).hexdigest()
            fields=('bbox','source_bbox','class','material','scene_shape','shape','renderer','rc10m_check')
            old={k:frame['synthetic'][k] for k in fields}
            old.update(orig_class='traffic sign',frame_qc='passed')
            obj=copy.deepcopy(old)
            annotate(raw,im,[obj])
            item=obj.pop('ro_notice')
            check(obj==old and hashlib.sha256(im).hexdigest()==before and item['semantic_verified'] is False,
                  'adapter changed original outputs')
            rows+=1
            flags.update(item['reasons'])
            hits+=item['advice']=='hold'
            contexts+=bool(item.get('context'))
            if item['reasons'] or item.get('context'):
                details.append(dict(page=r['page'],variant=variant,notice=item))
        summary[variant]=dict(count=rows,hints=hits,context=contexts,reasons=dict(flags))
    check(summary['main']['count']==1060 and summary['alternate']['count']==30,'coverage mismatch')
    spec=dict(summary=summary,cases=details,guard_sha=digest(Path(__file__).with_name('rc11_render_guard.py')),
              adapter_sha=digest(Path(__file__).with_name('tsr_ro_notice.py')),input_sha=EVIDENCE)
    save(out,spec)
    print(summary)


if __name__=='__main__':
    cv2.setNumThreads(1)
    base=Path(sys.argv[1]).resolve()
    out=Path(sys.argv[2]).resolve()
    check(base==Path.home()/'ADLoop' and out.is_relative_to(base/'rc11-private') and base.drive.upper()=='C:',
          'private local directory')
    replay(base,out)
