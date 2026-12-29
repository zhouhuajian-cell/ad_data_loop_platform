"""Freeze the appearance-control subset before any candidate scores are available."""
import json
import sys
from pathlib import Path
from collections import Counter

from rc11_common import check, verified, key, save, digest
from rc11_metrics import iou

REFERENCE = '942363054b61267d7d34bec5debc7ac3412d4e87669ba572421bc1629125bbe4'
QC = '4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd'


def selected(row):
    check(row['independent_detector']==QC and row['training_eligible'] is False
          and row['labels_complete'] is False, 'reference type')
    linked = [x for x in row['original_independent'] if x['association']=='replacement_parent']
    if len(linked)!=1 or row['review_queue']=='edit_contact':
        return None
    obj, other = row['synthetic'],linked[0]
    check(other['nearest_target']==obj['target_id'], 'association drift')
    boxes = [obj['source_bbox'],obj['bbox'],other['box']]
    overlap = min(iou(boxes[i],boxes[j]) for i,j in ((0,1),(0,2),(1,2)))
    if overlap<.75 or other['score']<.35:
        return None
    return dict(source=row['frame_id'],sha=row['render_sha256'],target=obj['target_id'],
                rect=obj['bbox'],shape=obj['shape'],min_iou=overlap,confidence=other['score'])


def freeze(path,out):
    refs = [json.loads(l) for l in verified(path,REFERENCE).splitlines()]
    rows = [s for s in (selected(r) for r in refs) if s]
    rows.sort(key=lambda r:r['source'])
    check(len(refs)==1060 and len(rows)==len({x['source'] for x in rows})==419, 'selection drift')
    result = dict(reference=REFERENCE,version='paired-ro-v1',targets=rows,training_eligible=False)
    out.parent.mkdir(exist_ok=True,parents=True)
    save(out,result)
    print(digest(out),key(result),dict(Counter(x['shape'] for x in rows)))


if __name__=='__main__':
    freeze(Path(sys.argv[1]),Path(sys.argv[2]))
