"""Score a finite set of priority routing rules on existing reference panels, never the blind challenge."""
from pathlib import Path
import argparse
import csv
import json

from rc11_common import check, digest, save
from rc11_priority import RULES, route
from rc11_metrics import PANEL_SHA, COUNTRY_SHA, pinned, indexed, evaluate


def tier(records, known, cfg, rule):
    output = {}
    for sid,r in records.items():
        cc = known[sid]['country']
        cutoff = cfg['thresholds'].get(cc,cfg['generic'])
        chosen = [x for x in r['detections'] if route(x['box'],x['score'],cutoff,rule)=='priority']
        output[sid] = {'sha':sid,'detections':chosen}
    return output


def compact(r):
    return {k:r[k] for k in ('image','box','small24','empty_fp','n','positive','empty','ad_fp','rear_fp')}


def rank_file(private,seed,scope,arms,panels):
    base = private/'metrics'
    cfg = pinned(base/'config/countries.json',COUNTRY_SHA)
    ref = pinned(base/'panels1/panels.json',PANEL_SHA)
    results = dict(seed=seed,models={},rules=RULES,labels=PANEL_SHA,operating=COUNTRY_SHA,
                   source=digest(Path(__file__).resolve().with_name('rc11_priority.py')),panels={})
    for panel in panels:
        label_file = base/'panels1'/(panel+'.jsonl')
        check(digest(label_file)==ref['panels'][panel],'source label hash')
        labels = indexed(label_file.read_bytes(),panel)
        result = {}
        for arm in arms:
            run = private/('seed%d'%seed)
            folder = base/'ref-v2' if arm=='M' else run/'evidence'/arm
            original_file = folder if arm=='M' else run/scope/arm
            meta = json.loads((original_file/'summary.json').read_bytes())
            original = meta['panels'][panel]
            path = folder/'predictions'/(panel+'.jsonl')
            check(meta['manifest_sha256']==PANEL_SHA and digest(path)==original['predictions_sha256'],'unbound')
            preds = indexed(path.read_bytes(),panel)
            check(preds.keys()==labels.keys(),'frame set')
            from rc11_common import WEIGHTS_SHA
            results['models'][arm] = WEIGHTS_SHA if arm=='M' else json.loads((folder/'done.json').read_bytes())['weight']
            for name in RULES:
                accepted = tier(preds,labels,cfg,name)
                score,_ = evaluate(panel,labels,accepted,cfg)
                if name=='preserve':
                    check(compact(original['micro'])==compact(score['micro']), 'reference reproduction')
                record = dict(arm=arm,rule=name,micro=compact(score['micro']),
                              countries={cc:compact(data) for cc,data in score['countries'].items()})
                result[arm+'-'+name] = record
        results['panels'][panel] = result
    return results


def value(record):
    im = record['micro']['image']
    box = record['micro']['box']
    return [round(100*(z or 0),2) for z in [im['p'],im['r'],box['p'],box['r']]]


def export(result,out):
    out.mkdir(exist_ok=False, parents=True)
    save(out/'scores.json',result)
    with (out/'scores.csv').open('x',encoding='utf-8-sig',newline='') as f:
        w = csv.writer(f)
        w.writerow(['seed','panel','weights','priority','cc','image_tp','image_fp','image_fn','image_p','image_r',
                    'box_tp','box_fp','box_fn','box_p','box_r','empty_fp','small24_recall'])
        for panel,records in result['panels'].items():
            for r in records.values():
                for cc,row in [('micro',r['micro']),*r['countries'].items()]:
                    w.writerow([result['seed'],panel,r['arm'],r['rule'],cc]+
                               [row[t][v] for t in ('image','box') for v in ('tp','fp','fn','p','r')]+
                               [row['empty_fp'],row['small24']['r']])
    for k,rec in result['panels']['native'].items():
        if rec['arm']=='M' or rec['micro']['image']['p']>=.95:
            print(k,value(rec),value(result['panels']['external'][k]))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('private',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--seed',type=int,default=20261229)
    p.add_argument('--arms',default='MABCD')
    p.add_argument('--scope',choices=['primary','all'],default='primary')
    args=p.parse_args()
    check(set(args.arms)<=set('MABCD') and len(set(args.arms))==len(args.arms),'unknown arm')
    export(rank_file(args.private,args.seed,args.scope,args.arms,['native','external']),args.out)
