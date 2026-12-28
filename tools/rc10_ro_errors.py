"""Read frozen RC10M RO evaluation artifacts only. Run with python -B."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path('/data/models/tsr_sign_global/runs')
ARM = ROOT / 'rc10_1228/serial1/rc10m'
PANELS = ROOT / 'tsr-recovery-rc8-20261227/panels1'
CUT = .89


def iou(a,b):
    w=max(0,min(a[2],b[2])-max(a[0],b[0]))
    h=max(0,min(a[3],b[3])-max(a[1],b[1]))
    return w*h/(area(a)+area(b)-w*h)


def area(a):
    return (a[2]-a[0])*(a[3]-a[1])


def overlap(z,boxes):
    return max((iou(z,g) for g in boxes),default=0)


def read_ro(path):
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            if row['country'] == 'RO':
                yield row


def match(boxes, truth):
    remaining = truth.copy()
    good, bad = [], []
    for box in boxes:
        if overlap(box, remaining) >= .5:
            gt = max(remaining, key=lambda g: iou(box, g))
            remaining.remove(gt)
            good.append((box, gt))
        else:
            bad.append(box)
    return good, bad, remaining


def size(box):
    w = min(box[2]-box[0], box[3]-box[1])
    return 'S' if w < 16 else 'M' if w < 32 else 'L'


def source(hit):
    scores = hit['scores']
    if 'tile' not in scores:
        return 'no_tile'
    return 'tile_only' if len(scores) == 1 else 'mixed'


def analyze(split, count):
    panels = list(read_ro(PANELS / f'{split}.jsonl'))
    rows = list(read_ro(ARM / f'comparison/{split}-paired.jsonl'))
    labels = {x['sha']: x['labels'] for x in panels}
    assert len(labels) == len(panels) == len(rows) == count
    assert set(labels) == {x['sha'] for x in rows}
    with (ARM / f'features/{split}.jsonl').open() as stream:
        features = {x['sha']: x['hits'] for x in map(json.loads, stream)
                    if x['sha'] in labels}
    c = Counter()
    for x in rows:
        lab = labels[x['sha']]
        assert lab == x['labels']
        gt = lab['front']
        hits = features[x['sha']]
        by_box = {tuple(h['box']): h for h in hits}
        d = x['rc10m']
        boxes = d['boxes']
        assert d['scores'] == sorted(d['scores'], reverse=True)
        full, errors, missed = match(boxes, gt)
        assert len(full) == d['matched'] and sorted(errors) == sorted(d['fp'])
        assert sorted(missed) == sorted(d['missed'])
        assert len(boxes) == len(d["scores"])
        keep = [z for z, s in zip(boxes, d['scores']) if s >= CUT]
        tp, fp, fn = match(keep, gt)
        c.update(dict(tp=len(tp), fp=len(fp), fn=len(fn), positive=bool(gt),
                      output=bool(keep), hit=bool(tp), fp_frame=bool(fp),
                      negative_output=bool(keep and not gt), rear=len(lab['rear']),
                      ignored=d['ignored'], filtered_fp=len(errors)-len(fp)))
        for tag, items in [('tp', [z for z, _ in tp]), ('fp', fp)]:
            for z in items:
                c[tag+'_tile_ge04'] += by_box[tuple(z)]['scores'].get('tile', 0) >= .4
        for z, g in tp:
            c['tp_'+size(g)] += 1
            c['tp_'+source(by_box[tuple(z)])] += 1
        for z in fp:
            c['fp_'+size(z)] += 1
            c['fp_'+source(by_box[tuple(z)])] += 1
            for key in ('rear', 'ad'):
                c['fp_touch_'+key] += overlap(z, lab[key]) > 0
            kind = next((key for key in ('rear', 'ad') if overlap(z, lab[key]) >= .5), None)
            if not kind:
                v = overlap(z, gt)
                kind = ('duplicate' if v >= .5 else 'loc' if v >= .1 else
                        'inside' if any(g[0] <= z[0] and g[1] <= z[1] and
                                        g[2] >= z[2] and g[3] >= z[3] for g in gt)
                        else 'other')
            c['fp_'+kind] += 1
            if kind == 'other':
                c['other_'+size(z)] += 1
                c['other_zero'] += overlap(z, gt) == 0
            if kind == 'loc':
                c['loc_fn'] += overlap(z, fn) >= .1
        for g in fn:
            c['fn_'+size(g)] += 1
            aligned = [h for h in hits if iou(h['box'], g) >= .5]
            if g not in missed:
                reason = 'filtered'
                h = by_box[tuple(next(z for z, t in full if t == g))]
            elif aligned:
                reason = 'candidate'
                h = max(aligned, key=lambda h: h['detection'])
            else:
                reason = 'near' if overlap(g, by_box) >= .1 else 'absent'
                h = None
            c[reason] += 1
            c[reason+'_'+size(g)] += 1
            if h:
                c[reason+'_'+source(h)] += 1
                c[reason+'_weak_det'] += h['detection'] < .3
                c[reason+'_weak_face'] += h['face_score'] < .5
    print(split, json.dumps(dict(sorted(c.items()))))


if __name__ == '__main__':
    policy = (ARM / 'policy/policy.json').read_bytes()
    assert sha256(policy).hexdigest() == 'acb72cb2299682801dd7c2bb4cdca99b7327ed579dd32b878277e33c0cd7ff2e'
    assert json.loads(policy)['choice']['params']['cut'] == .3
    analyze('native', 120)
    analyze('external', 38)
