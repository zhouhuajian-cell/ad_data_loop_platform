"""Seed-level sensitivity and paired repeated-measures intervals, no test-time fitting."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import numpy as np
from rc11_common import check, digest, save
from rc11_effects import points, differences, describe, SIGNS, METRICS, SEED, ARMS
from rc11_report import CC, PANELS, study


def wide_metrics(frame):
    return [frame[m][k] for m in ('image','box') for k in ('tp','fp','fn')]


def materialize(roots, panel, hashes):
    rows,identity = [],[]
    for root in roots:
        seedrows = []
        for arm in ARMS:
            f = root/arm/'frames.jsonl'
            check(digest(f)==hashes[len(rows)][arm], 'unbound scored frame')
            records = [r for r in map(json.loads,f.read_bytes().splitlines()) if r['panel']==panel]
            signature = [(r['sha'], r['country'], r['threshold'], r['positive'], r['box']['tp']+r['box']['fn'])
                         for r in records]
            if not identity:
                identity = signature
            check(identity==signature and len(records)>0, 'frame key or ordering mismatch')
            seedrows.append([wide_metrics(r) for r in records])
        rows.append(seedrows)
    data = np.transpose(np.asarray(rows,dtype=np.float64),(2,0,1,3))
    check(np.all(data[:,:,0,:]==data[:,0:1,0,:]), 'nonconstant RC10M reference')
    return data,identity


def reduce_effects(each, draws, seed_weights, units):
    # K fitted models, always resampled as complete M-A-B-C-D sets.
    count = len(each)
    by_seed = differences(each)
    mean = np.mean(each,axis=0)
    draws_avg = np.sum(np.where(seed_weights[:,:,None,None]>0,draws,0)*
                       seed_weights[:,:,None,None],axis=1)/count
    intervals = describe(differences(mean),differences(draws_avg) if units>1 else None)
    for idx,tag in enumerate(SIGNS):
        for col,m in enumerate(METRICS):
            a = by_seed[:,idx,col]
            row = intervals[tag][m]
            if np.isfinite(a).all():
                row.update(min_pp=float(a.min()),max_pp=float(a.max()),
                           wins=int((a>1e-8).sum()),losses=int((a< -1e-8).sum()))
    absolute = {arm:{m:float(mean[i,j]) if np.isfinite(mean[i,j]) else None
                     for j,m in enumerate(METRICS)} for i,arm in enumerate(ARMS)}
    return dict(effects=intervals,absolute=absolute,units=units)


def evaluate(data,identity,groups,reps,random):
    nseeds = data.shape[1]
    check(nseeds>=2 and len(identity)==len(data) and data.shape[2:]==(5,6),'repeat dimensions')
    cc_groups = defaultdict(lambda:defaultdict(list))
    for i,(sid,cc,_,_,_) in enumerate(identity):
        cc_groups[cc][groups[sid] if groups else sid].append(i)
    by_seed = random.multinomial(nseeds,[1/nseeds]*nseeds,size=reps)
    micro = np.zeros((reps,nseeds,5,6))
    averaged = np.zeros((reps,nseeds,5,4))
    countries = {}
    saved = []
    total = 0
    for cc,parts in sorted(cc_groups.items()):
        n = len(parts)
        total += n
        counts = np.array([data[ids].sum(axis=0) for ids in parts.values()])
        draws = np.empty_like(micro)
        for start in range(0,reps,100):
            m = min(100,reps-start)
            weight = random.multinomial(n,[1/n]*n,size=m)
            draws[start:start+m] = (weight @ counts.reshape(n,-1)).reshape(m,nseeds,5,6)
        micro += draws
        scores = points(draws)
        averaged += scores/len(cc_groups)
        actual = points(counts.sum(axis=0))
        saved.append(actual)
        countries[cc] = reduce_effects(actual,scores,by_seed,n)
    countries['micro'] = reduce_effects(points(data.sum(axis=0)),points(micro),by_seed,total)
    countries['macro'] = reduce_effects(np.mean(saved,axis=0),averaged,by_seed,total)
    return countries


def run(private,specs,draws=4000):
    check(len(specs)>=2 and len(set(s for s,_ in specs))==len(specs),'two distinct seeds required')
    groups = json.loads((private/'check/split-v2.json').read_bytes())['panel_groups']
    roots,hashes,models = [],[],[]
    for seed,scope in specs:
        item = study(private,seed,scope)
        models.append(item['models'])
        base = private/('seed%d'%seed)
        roots.append(base/scope)
        hashes.append(json.loads((base/('analysis-'+scope)/'effects.json').read_bytes())['arm_frame_hashes'])
    output = {'seeds':[s for s,_ in specs],'models':models,'draws':draws,'seed':SEED,'panels':{}}
    for split in ('native','external'):
        data,ids = materialize(roots,split,hashes)
        results = evaluate(data,ids,groups[split],draws,np.random.default_rng(SEED+len(output['panels'])))
        for cc,item in results.items():
            for m in METRICS:
                y = [item['effects'][k][m]['pp'] for k in ('D-M','A-M','hard','simulation')]
                check(None in y or abs(y[0]-sum(y[1:]))<1e-6,'decomposition mismatch')
        output['panels'][split] = results
    return output


def export(data,out):
    out.mkdir(exist_ok=False,parents=True)
    save(out/'repeats.json',data)
    with (out/'多种子复算.csv').open('x',encoding='utf-8-sig',newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['面板','国家','单位数','差分','指标','均值变化(百分点)','最低变化','最高变化',
                         '提升次数','下降次数','种子数','区间下界','区间上界','RC10M%','A%','B%','C%','D%'])
        for panel,rows in data['panels'].items():
            for cc,r in rows.items():
                for k,fields in r['effects'].items():
                    for m,v in fields.items():
                        vals = [r['absolute'][a][m] for a in ARMS]
                        writer.writerow([PANELS[panel],dict(CC,micro='微平均',macro='宏平均')[cc],r['units'],
                                         k,m,v['pp'],v.get('min_pp'),v.get('max_pp'),v.get('wins'),
                                         v.get('losses'),len(data['seeds']),v.get('lo'),v.get('hi'),
                                         *[x*100 if x is not None else None for x in vals]])


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('private',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('runs',nargs='+')
    ap.add_argument('--draws',type=int,default=4000)
    args = ap.parse_args()
    specs = [(int(k.split(':')[0]),k.split(':')[1]) for k in args.runs]
    check(all(s in ('primary','all') for _,s in specs),'invalid scope')
    export(run(args.private,specs,args.draws),args.out)
