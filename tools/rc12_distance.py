"""Range proxy. Precision by predicted extent, recall by true extent; never infer meters."""
import json,sys,csv
from pathlib import Path
from collections import Counter
from rc11_metrics import rank,match,short_side,COUNTRY_SHA,pinned,checked,PANEL_SHA
from rc11_common import check,digest,save

BANDS=((0,24),(24,48),(48,10000),(24,10000),(32,10000),(64,10000))
def inside(b,lo,hi):
    return lo<=short_side(b)<hi

def measure(gt,preds,cut):
    detections=[r for r in rank(gt,preds)[0] if r[0]>=cut]
    assigned=match(detections,.5)
    hits={g for g in assigned if g is not None}
    for lo,hi in BANDS:
        pr=[g for d,g in zip(detections,assigned) if inside(d[1],lo,hi)]
        truth={i for i,b in enumerate(gt['front']) if inside(b,lo,hi)}
        yield (lo,hi),Counter(predicted=len(pr),true_predictions=sum(x is not None for x in pr),
            gt=len(truth),found=len(hits&truth),joint=sum(g in truth for g in pr))
def rate(a,b):return a/b if b else None

def run(private,out):
    base=private/'metrics'
    cfg=pinned(base/'config/countries.json',COUNTRY_SHA)
    meta=pinned(base/'panels1/panels.json',PANEL_SHA)
    rows=list(map(json.loads,checked(base/'panels1/native.jsonl',meta['panels']['native'])[0].splitlines()))
    report=[]
    for a in ['M','H','S','A','B','C','D']:
        path=base/'ref-v2' if a=='M' else private/('rc12' if a in 'HS' else 'seed20261229')/'evidence'/a
        ref=base/'ref-v2' if a=='M' else private/('rc12/scores-2' if a in 'HS' else 'seed20261229/primary')/a
        r=json.loads((ref/'summary.json').read_bytes())['panels']['native']
        file=path/'predictions/native.jsonl'
        check(digest(file)==r['predictions_sha256'],'raw binding')
        data={v['sha']:v['detections']for v in map(json.loads,file.read_bytes().splitlines())}
        totals={}
        for x in rows:
            c=x['country']
            cut=cfg['thresholds'].get(c,cfg['generic'])
            for band,counts in measure(x['labels'],data[x['sha']],cut):
                for cc in (c,'all'):
                    totals.setdefault((cc,band),Counter()).update(counts)
        for (cc,(lo,hi)),z in sorted(totals.items()):
            line=dict(model=a,cc=cc,lo=lo,hi=hi,**z,p=rate(z['true_predictions'],z['predicted']),
                      r=rate(z['found'],z['gt']),strict_r=rate(z['joint'],z['gt']))
            report.append(line)
            if cc=='all' and (lo,hi) in BANDS[1:4] and a in 'MHS':
                print(a,lo,hi,z['predicted'],z['gt'],*[round(line[k]*100,2) for k in ['p','r','strict_r']])
        for field,want in [('found',r['micro']['box']['tp']),('true_predictions',r['micro']['box']['tp'])]:
            check(sum(totals['all',b][field] for b in BANDS[:3])==want,'broken partition')
    out.mkdir(exist_ok=False)
    save(out/'metrics.json',report)
    with (out/'按尺寸统计.csv').open('x',encoding='utf-8-sig',newline='')as stream:
        writer=csv.DictWriter(stream,fieldnames=list(report[0]))
        writer.writeheader();writer.writerows(report)
if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
