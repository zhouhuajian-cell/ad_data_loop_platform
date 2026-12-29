"""Read-only recomputation for the frozen RC12 semantics and RC13 detection tables."""
import argparse
import csv
from collections import Counter
import hashlib
import io
import json
from pathlib import Path

ROOT = Path.home() / 'ADLoop/platform/数据交付'


def read(path, pin):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != pin:
        raise ValueError(f'Unexpected snapshot: {path.name}')
    return data


def stats(v):
    if not (0 <= v['tp_gt'] <= v['located'] <= v['gt'] and 0 <= v['tp_pred'] <= v['pred']):
        raise ValueError('inconsistent counts')
    return dict(p=v['tp_pred']/v['pred'] if v['pred'] else None,
                r=v['tp_gt']/v['gt'] if v['gt'] else None,
                ceiling=v['located']/v['gt'] if v['gt'] else None,
                missed=v['gt']-v['located'], wrong=v['located']-v['tp_gt'],
                correct=v['tp_gt'], gt=v['gt'])


def semantics(root):
    folder = root/'TSR-20261229/signnet'
    data = json.loads(read(folder/'bands.json',
        '17b988525c847306df269aca09aa613bbe2d6153bbc5296bcdc6c6fdfa3cc710'))
    report = json.loads(read(folder/'report.json',data['reference']))
    names = {r['code']:r['cn_name'] for r in report['taxonomy'] if r['type']=='business'}
    if len(names)!=34 or names.keys()!=data['classes'].keys():
        raise ValueError('taxonomy drift')
    groups = data['group']
    result = {}
    for cc,g in groups.items():
        result[cc] = {k:stats(g[k]) for k in ('medium','near')}
        result[cc]['combined'] = stats(Counter(g['medium'])+Counter(g['near']))
    classes = {names[k]:v for k,v in data['classes'].items()}
    full = result['all']['combined']
    if any(sum(v[key] for v in classes.values())!=full[key] for key in ('gt','correct')):
        raise ValueError('class totals')
    if sum(v['located'] for v in classes.values())!=full['gt']-full['missed']:
        raise ValueError('location totals')
    return dict(results=result, classes=classes, zeros=[k for k,v in classes.items()
                                                       if v['gt'] and not v['correct']])


def detection(root):
    raw = read(root/'TSR-RC13-20261229/countries.csv',
               '6ff12698fae290a7710e1957d77a21a2ae0574b291890dd19e43d8041d75a27e')
    results = {}
    for row in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        if row['代码'] not in ('AT','CZ') or row['范围']!='中近景':
            continue
        tp,pred = map(int,row['正确预测 / 预测'].split('/'))
        hit,gt = map(int,row['找回 / 应检'].split('/'))
        if gt!=int(row['原应检']):
            raise ValueError('denominator drift')
        results[row['样本']+row['代码']] = dict(fp_before=int(row['原预测'])-int(row['原正确预测']),
             fp_after=pred-tp, found_before=int(row['原找回']),found_after=hit,
             p=tp/pred, r=hit/gt, meets_numeric_target=tp*100>=95*pred and hit*100>=90*gt)
    if len(results)!=6:
        raise ValueError('panels')
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    path=parser.parse_args().root
    print(json.dumps(dict(semantics=semantics(path),detection=detection(path)),ensure_ascii=False,indent=2))
