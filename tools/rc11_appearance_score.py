"""Secondary matched-image attribution. Does not modify primary experiments."""
from pathlib import Path
import argparse
import csv
import json
import numpy as np

from rc11_common import check, digest, key, POLICY_SHA, PANEL_SHA, WEIGHTS_SHA, save
from rc11_effects import process_panel, SEED, METRICS
from rc11_report import load, CC, PANELS, checked_summary

TRIAL = 20261229
SUBSET = '3b66f0c63b3ca243b2c48b1d8fa4bf8882892ad4f7e3eaec2528f9350c76f839'
PATCHES = '5ceefa633e2db7d4d915919c91b588b4d076b751566c5200bdf6a62009dd405e'
MAPPING = {'M':'M','A':'E','B':'F','C':'C','D':'D'}
MEASURES = {'C−E':'C-A','D−F':'D-B','局部替换平均贡献':'simulation','两次效应之差':'interaction'}


def check_pair(weak, synth):
    for k in ('order','parent','inputs','hyper','augment','loss','seed'):
        check(weak[k]==synth[k], 'not a matched pair: '+k)
    check(synth['seed']==TRIAL and synth['parent']==WEIGHTS_SHA and
          (weak['arm'],synth['arm']) in [('E','C'),('F','D')], 'wrong control')
    check(weak['weak_control'] and weak['patches']==PATCHES and weak['restored_per_pass']==419,
          'control identity')


def verify_source(folder,arm,panels):
    meta = load(folder/'identity.json')
    done = load(folder/'done.json')
    check(meta['seed']==TRIAL and meta['arm']==arm and meta['mode']=='fit' and
          key(meta)==done['stamp'] and done['stats']['updates']==3273 and
          done['stats']['samples']==104736 and done['stats']['counts']['unassigned']==0,
          'invalid fit')
    count = done['stats']['counts']
    n = 1257 if arm in 'EF' else 0
    check(count.get('restored',0)==n and count['sim']==3180-n, 'unmatched exposures')
    folder = folder/'predictions'
    pred = load(folder/'identity.json')
    check(pred['weight']==done['weight'] and pred['arm']==arm and pred['seed']==TRIAL and
          pred['policy']==POLICY_SHA and pred['panel']==PANEL_SHA and not pred['smoke'], 'panel binding')
    for p in panels:
        split = load(folder/(p+'.done.json'))
        check(split['identity']==key(pred) and split['sha']==digest(folder/(p+'.jsonl')), 'prediction digest')
    return meta,done['weight']


def prepare(private,scope,reps=4000):
    weak = private/'counterfactual'
    check(digest(weak/'subset.json')==SUBSET, 'published subset changed')
    groups = load(private/'check/split-v2.json')['panel_groups']
    selected = ('native','external','site') if scope=='all' else ('native','external')
    models,stamps = {},{}
    summaries = {}
    frames = {p:{} for p in selected}
    for ref,arm in MAPPING.items():
        folder = (weak if arm in 'EF' else private)/('seed%d'%TRIAL)
        if arm=='M':
            evidence = scores = private/'metrics/ref-v2'
            models[arm] = WEIGHTS_SHA
        else:
            evidence = folder/'evidence'/arm
            scores = folder/scope/arm
            stamps[arm],models[arm] = verify_source(evidence,arm,selected)
        summary = checked_summary(scores,selected)
        summaries[arm] = {p:summary['panels'][p] for p in selected}
        for p in selected:
            check(digest(evidence/'predictions'/(p+'.jsonl'))==summaries[arm][p]['predictions_sha256'],
                  'mismatched summary')
            frames[p][ref] = []
        for line in (scores/'frames.jsonl').read_bytes().splitlines():
            row = json.loads(line)
            if row['panel'] in frames:
                frames[row['panel']][ref].append(row)
    for a,b in [('E','C'),('F','D')]:
        check_pair(stamps[a],stamps[b])
    outcome = {}
    for p,frame in frames.items():
        pair = process_panel(frame,groups[p],p,reps,np.random.default_rng(SEED+selected.index(p)))
        outcome[p] = {country:dict(units=obj['units'],frames=obj['frames'],
            contrasts={name:obj['effects'][id] for name,id in MEASURES.items()})
            for country,obj in pair.items()}
    return dict(seed=TRIAL,draws=reps,subset=SUBSET,restored=419,models=models,panels=outcome,
                summaries=summaries,formal_eligible=False)


def export(report,out):
    out.mkdir(exist_ok=False,parents=True)
    save(out/'appearance.json',report)
    with (out/'同画面牌面干预.csv').open('x',encoding='utf-8-sig',newline='') as stream:
        rows = csv.writer(stream)
        rows.writerow(['评测集','国家','图片数','抽样单位','干预对照','指标','变化(百分点)','95%下界','95%上界',
                       'C组','原牌E组','D组','原牌F组'])
        for p,data in report['panels'].items():
            for cc,obj in data.items():
                for title,vals in obj['contrasts'].items():
                    for m in METRICS:
                        item = vals[m]
                        what,field = m.split('_')
                        value = []
                        for a in 'CEDF':
                            r = report['summaries'][a][p]
                            s = r[cc] if cc in ('micro','macro') else r['countries'][cc]
                            value.append(s[what][field])
                        row = [PANELS[p],dict(CC,micro='微平均',macro='宏平均')[cc],obj['frames'],
                               obj['units'],title,m,item['pp'],item.get('lo'),item.get('hi'),*value]
                        rows.writerow(row)


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('private',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--scope',choices=['primary','all'],default='primary')
    args = parser.parse_args()
    export(prepare(args.private,args.scope),args.out)
