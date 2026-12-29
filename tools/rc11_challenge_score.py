"""Evaluate one frozen candidate against three anonymous, AI-only independent reads."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
import json

from rc11_common import check, digest, key, verified, save, WEIGHTS_SHA, POLICY_SHA
from rc11_metrics import COUNTRY_SHA, iou, pinned, indexed
from rc11_priority import route, RULES

PIN='dffdeceea60412a9cd6ace0e78946761faba85de2401bd8a02a65bcc3b7e7dd2'
READERS='abc'


def rating(record):
    verdict=record['verdict']
    check(verdict in ('yes','no','uncertain') and type(record['boxes']) is list, 'verdict')
    check(bool(record['boxes'])==(verdict=='yes'), 'box count')
    for box in record['boxes']:
        check(type(box) is list and len(box)==4 and all(type(n) is int for n in box)
              and 0<=box[0]<box[2]<=1920 and 0<=box[1]<box[3]<=1080,'image coordinates')
    return verdict,record['boxes']


def freeze(root,out):
    # No decisions, pictures or label counts are displayed during the freeze.
    order=json.loads((root/'order.json').read_bytes())
    check(order['source']==PIN,'wrong inventory')
    raw=json.loads(verified(root/'screen.json',PIN))
    ids={r['sha'] for r in raw['samples']}
    check(len(ids)==192,'coverage')
    fingerprint={}
    for name in READERS:
        source=root/('blind-'+name)
        path=source/'ratings.jsonl'
        rows=list(map(json.loads,path.read_bytes().splitlines()))
        mapping=order['orders'][name]
        check(len(rows)==len(set(r['id'] for r in rows))==len(mapping)==192 and
              set(r['id'] for r in rows)==set(mapping) and set(mapping.values())==ids,'ratings missing')
        for row in rows:
            rating(row)
            image=source/'frames'/(row['id']+'.jpg')
            check(digest(image)==mapping[row['id']],'anonymous input drift')
        fingerprint[name]=digest(path)
    doc=dict(sha=PIN,orders=digest(root/'order.json'),decisions=fingerprint,n=len(ids),
             approved_truth=False,reviewer='assistant_visual')
    save(out,doc)
    print('locked',digest(out),len(ids),len(fingerprint))


def read_frozen(root,pin):
    lock=json.loads(verified(root/'review-lock.json',pin))
    check(lock['sha']==PIN and not lock['approved_truth'],'approval drift')
    order=json.loads(verified(root/'order.json',lock['orders']))['orders']
    votes=defaultdict(list)
    for name in READERS:
        path=root/('blind-'+name)/'ratings.jsonl'
        for line in verified(path,lock['decisions'][name]).splitlines():
            r=json.loads(line)
            votes[order[name][r['id']]].append(rating(r))
    check(len(votes)==192 and all(len(v)==3 for v in votes.values()),'missing reviews')
    return votes


def verdict(votes,minimum=2):
    count=Counter(v[0] for v in votes)
    return 'yes' if count['yes']>=minimum else 'no' if count['no']>=minimum else 'uncertain'


def counts(votes,boxes,min_agree):
    label=verdict(votes,min_agree)
    if label=='uncertain':
        return dict(unsure=1)
    positive=int(label=='yes')
    picked=int(bool(boxes))
    matched=sum(any(iou(b,g)>=.5 for b in boxes for g in truth)
                for decision,truth in votes if decision=='yes')
    return dict(n=1,pos=positive,det=picked,tp=picked*positive,located=int(matched>=2),
                no_sign_fp=picked*(1-positive),skipped=positive*(1-picked))


def metrics(row):
    def ratios(a,b,c):
        return dict(tp=a,fp=b-a,fn=c-a,p=a/b if b else None,r=a/c if c else None,
                    f05=1.25*a/(b+.25*c) if b+.25*c else None)
    return dict(n=row['n'],unsure=row['unsure'],positive=row['pos'],empty=row['n']-row['pos'],
                hit=ratios(row['tp'],row['det'],row['pos']),
                overlap=ratios(row['located'],row['det'],row['pos']))


def load_predictions(root,seed,arm,weight):
    data=root/'results'/('%d-%s-challenge'%(seed,arm))
    identity=json.loads((data/'identity.json').read_bytes())
    done=json.loads((data/'done.json').read_bytes())
    check(key(identity)==done['identity'] and identity['data']==PIN and identity['weights']==weight
          and identity['policy']==POLICY_SHA and identity['seed']==seed and identity['arm']==arm
          and not identity['calibration'] and done['n']==192,'prediction drift')
    return indexed(verified(data/'output.jsonl',done['sha']),'challenge')


def evaluate(private,proposed,pin,ratings_sha):
    spec=json.loads(verified(proposed,pin))
    check(spec['weights']['M']==WEIGHTS_SHA and spec['operating']==COUNTRY_SHA and
          spec['rule'] in RULES and spec['gate_sha']==digest(Path(__file__).with_name('rc11_priority.py')),
          'proposal not frozen')
    root=private/'challenge'
    frames=json.loads(verified(root/'screen.json',PIN))['samples']
    labels=read_frozen(root,ratings_sha)
    cfg=pinned(private/'metrics/config/countries.json',COUNTRY_SHA)
    methods={'RC10M':('M','preserve'),'raw':(spec['arm'],'preserve'),
             'priority':(spec['arm'],spec['rule'])}
    data={}
    for a in sorted(set(a for a,_ in methods.values())):
        seed=20261229 if a=='M' else spec['seed']
        data[a]=load_predictions(root,seed,a,spec['weights'][a])
        check(data[a].keys()==labels.keys(),'unaligned test')
    result=dict(approved_truth=False,order=digest(root/'order.json'),proposal=pin,ratings=ratings_sha,
                arm=spec['arm'],rule=spec['rule'],assessments={})
    for minimum in (2,3):
        by_variant={}
        for variant,(a,rule) in methods.items():
            counters=defaultdict(Counter)
            for r in frames:
                sid=r['sha']
                cc=r['country']
                cut=cfg['thresholds'].get(cc,cfg['generic'])
                boxes=[x['box'] for x in data[a][sid]['detections']
                       if route(x['box'],x['score'],cut,rule)=='priority']
                scored=counts(labels[sid],boxes,minimum)
                for k in ('all',r['kind'],cc):
                    counters[k].update(scored)
            by_variant[variant]={k:metrics(t) for k,t in counters.items()}
        result['assessments'][str(minimum)]=by_variant
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('private',type=Path)
    ap.add_argument('--freeze',action='store_true')
    ap.add_argument('--proposal',type=Path)
    ap.add_argument('--proposal-sha')
    ap.add_argument('--ratings-sha')
    ap.add_argument('--output',type=Path)
    a=ap.parse_args()
    if a.freeze:
        freeze(a.private/'challenge',a.private/'challenge/review-lock.json')
    else:
        result=evaluate(a.private,a.proposal,a.proposal_sha,a.ratings_sha)
        save(a.output,result)
        for n,info in result['assessments'].items():
            print(n, {k:v['all'] for k,v in info.items()})
