"""Explain fixed-cut decisions by inspecting score and IoU boundaries on the same frame."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

from rc11_common import check, digest, save
from rc11_metrics import rank, match, iou, indexed, pinned, PANEL_SHA, COUNTRY_SHA

PAIRS = ('MA','MC','AC','MB','MD','BD','AB','CD')
CATEGORIES = {'score':'分数跨阈值','iou':'匹配重叠度跨线','assignment':'一对一分配变化',
              'weak':'原有附近低分候选','absence':'另一侧无相近候选'}


def localize(labels, predictions, threshold):
    ranked,_ = rank(labels,predictions)
    taken = match(ranked,.50)
    hit = {g:(box,score) for (score,box,_),g in zip(ranked,taken) if g is not None and score>=threshold}
    return dict(hit=hit,ranked=ranked,cut=threshold)


def mechanism(before,after,g,truth):
    # Call with the non-hit on the left and the matching arm on the right.
    check(g not in before['hit'] and g in after['hit'] and before['cut']==after['cut'],'invalid event')
    matches = [(iou(box,truth),score,box) for score,box,_ in before['ranked']]
    box,score = after['hit'][g]
    original = max(matches,key=lambda r:(r[0],r[1]),default=(0.,0.,None))
    overlapping = [t for t in matches if t[0]>=.50]
    active = [t for t in matches if t[1]>=before['cut']]
    if overlapping:
        original = max(overlapping,key=lambda r:(r[1],r[0]))
        kind = 'assignment' if original[1]>=before['cut'] else 'score'
    elif any(t[0]>=.30 for t in active):
        original = max(active,key=lambda r:r[0])
        kind = 'iou'
    elif original[0]>=.30:
        kind = 'weak'
    else:
        kind = 'absence'
    return dict(reason=kind,miss_iou=original[0],miss_score=original[1] if original[2] else None,
                hit_iou=iou(box,truth),hit_score=score,same_box=bool(box==original[2]),
                near_score=kind=='score' and abs(original[1]-before['cut'])<=.01 and abs(score-after['cut'])<=.01,
                near_iou=kind=='iou' and abs(original[0]-.5)<=.05 and abs(iou(box,truth)-.5)<=.05)


def changes(left,right,labels):
    output = []
    for sign,miss,hit in [(1,left,right),(-1,right,left)]:
        indices = sorted(set(hit['hit'])-set(miss['hit']))
        if not indices:
            continue
        best = max(indices,key=lambda g:hit['hit'][g][1])
        for g in indices:
            info = mechanism(miss,hit,g,labels['front'][g])
            output.append(dict(delta=sign,gt=g,image_event=sign if not miss['hit'] and g==best else 0,**info))
    check(sum(x['image_event'] for x in output)==int(bool(right['hit']))-int(bool(left['hit'])),
          'image hit balance')
    return output


def compare(private,seed,scope,panel,arms):
    root = private/('seed%d'%seed)
    m = private/'metrics'
    config = pinned(m/'config/countries.json',COUNTRY_SHA)
    pin = pinned(m/'panels1/panels.json',PANEL_SHA)['panels'][panel]
    labels = m/'panels1'/(panel+'.jsonl')
    check(digest(labels)==pin,'label snapshot')
    gt = indexed(labels.read_bytes(),panel)
    x = {}
    for arm in arms:
        pred = (m/'ref-v2' if arm=='M' else root/'evidence'/arm)/'predictions'/(panel+'.jsonl')
        result = (m/'ref-v2' if arm=='M' else root/scope/arm)/'summary.json'
        info = json.loads(result.read_bytes())['panels'][panel]
        check(info['predictions_sha256']==digest(pred),'prediction snapshot')
        x[arm] = indexed(pred.read_bytes(),panel)
        check(x[arm].keys()==gt.keys(),'unpaired input')
    records = []
    for sid,frame in gt.items():
        cc = frame['country']
        threshold = config['thresholds'].get(cc,config['generic'])
        data = {a:localize(frame['labels'],pred[sid]['detections'],threshold) for a,pred in x.items()}
        for pair in PAIRS:
            if not set(pair)<=set(data):
                continue
            for event in changes(data[pair[0]],data[pair[1]],frame['labels']):
                records.append(dict(country=cc,pair=pair,threshold=threshold,panel=panel,
                                    frame=frame.get('name',sid) if panel=='native' else sid,**event))
    return records


def export(records,out):
    summary = defaultdict(lambda:defaultdict(Counter))
    for x in records:
        by_pair = summary[x['panel']][x['pair']]
        polarity = 'gained' if x['delta']>0 else 'lost'
        by_pair['box_'+polarity] += 1
        by_pair['box_'+polarity+'_'+x['reason']] += 1
        if x['image_event']:
            by_pair['image_'+polarity] += 1
            by_pair['image_'+polarity+'_'+x['reason']] += 1
            by_pair['image_near'] += int(x['near_score'] or x['near_iou'])
    out.mkdir(exist_ok=False,parents=True)
    save(out/'transitions.json',dict(summary=summary,events=records))
    with (out/'逐目标增减.csv').open('x',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['面板','对照顺序','国家','样本','标注序号','框命中变化','图命中变化','归类','同坐标',
                         '国家阈值','未命中侧分数','命中侧分数','未命中侧IoU','命中侧IoU'])
        for r in records:
            writer.writerow([r['panel'],r['pair'],r['country'],r['frame'],r['gt']+1,r['delta'],r['image_event'],
                             CATEGORIES[r['reason']],r['same_box'],r['threshold'],r['miss_score'],
                             r['hit_score'],r['miss_iou'],r['hit_iou']])
    print({panel:{pair:dict(values) for pair,values in pairs.items() if pair in ('AC','BD')} for panel,pairs in summary.items()})


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('private',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--seed',type=int,default=20261229)
    ap.add_argument('--scope',choices=['native-only','primary','all'],default='primary')
    ap.add_argument('--arms',choices=['MAC','MABCD'],default='MABCD')
    opts = ap.parse_args()
    panels = ['native'] if opts.scope=='native-only' else ['native','external']
    rows = [r for p in panels for r in compare(opts.private,opts.seed,opts.scope,p,opts.arms)]
    export(rows,opts.out)
