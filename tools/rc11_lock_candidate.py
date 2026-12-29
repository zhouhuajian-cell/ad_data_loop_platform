"""Lock one recommendation using only known country panels, before opening the 192 new ratings."""
import argparse
from pathlib import Path
import json
import statistics
import math

from rc11_common import check, digest, save, key, WEIGHTS_SHA
from rc11_priority import RULES
from rc11_metrics import COUNTRY_SHA, PANEL_SHA


def read(path):
    return json.loads(path.read_bytes())


def rank(studies, uncertainty):
    check(len(studies)>=2 and len({s['seed'] for s in studies})==len(studies),'repetition required')
    check([s['seed'] for s in studies] in ([20261229,20261230],[20261229,20261230,20261231]),
          'fixed sequence of paired seeds required')
    rules=digest(Path(__file__).with_name('rc11_priority.py'))
    for study in studies:
        check(study['source']==rules and study['models']['M']==WEIGHTS_SHA and
              study['operating']==COUNTRY_SHA and study['labels']==PANEL_SHA and
              study['rules']=={k:list(v) for k,v in RULES.items()}, 'unregistered options')
    check(uncertainty['seeds']==[s['seed'] for s in studies] and
          uncertainty['models']==[s['models'] for s in studies], 'wrong uncertainty experiment')

    def get(rec,panel,arm,rule,metric,subset='micro'):
        row=rec['panels'][panel][arm+'-'+rule]
        return (row['micro'] if subset=='micro' else row['countries'][subset])[metric]

    def mean(panel,arm,rule,metric,field,subset='micro'):
        values=[get(x,panel,arm,rule,metric,subset)[field] for x in studies]
        check(all(type(v) in (int,float) and math.isfinite(v) and 0<=v<=1 for v in values),
              'incomplete selection metric')
        return statistics.fmean(values)

    eligible=['M']
    reasons={}
    for arm in 'ABCD':
        tags=[]
        effect=uncertainty['panels']['native']['micro']['effects'][arm+'-M']
        check(all(type(effect[k]['pp']) in (float,int) and math.isfinite(effect[k]['pp'])
                  and (effect[k].get('lo') is None or type(effect[k]['lo']) in (float,int) and math.isfinite(effect[k]['lo']))
                  for k in ('image_p','image_r')), 'undefined paired effect')
        if any(effect[k]['pp'] is None or effect[k]['pp']<0 for k in ('image_p','image_r')):
            tags.append('full_image_regression')
        if not any((effect[k].get('lo') or 0)>0 for k in ('image_p','image_r')):
            tags.append('no_stable_full_gain')
        for slot in ('p','r'):
            if mean('native',arm,'preserve','image',slot,'RO')<mean('native','M','preserve','image',slot,'RO'):
                tags.append('ro_'+slot+'_regression')
        if not tags:
            eligible.append(arm)
        reasons[arm]=tags
    ranking=[]
    for arm in eligible:
        for rule in RULES:
            summary={}
            for split in ('native','external'):
                summary[split]={m+'_'+f:mean(split,arm,rule,m,f) for m in ('image','box') for f in ('p','r')}
            if summary['native']['image_p']<.95:
                continue
            # Use the actual nominated run too; never deploy a multi-run mean.
            if get(studies[0],'native',arm,rule,'image')['p']<.95:
                continue
            n,e=summary['native'],summary['external']
            value=[round(n['image_r'],9),round(n['image_p'],9),round(n['box_r'],9),
                   round(e['image_r'],9),round(e['image_p'],9),int(arm=='M'),int(rule in ('large16','large24'))]
            ranking.append(dict(arm=arm,rule=rule,value=value,means=summary))
    check(ranking,'no 95% priority candidate in known panels')
    ranking.sort(key=lambda x:x['value'],reverse=True)
    chosen=ranking[0]
    return dict(arm=chosen['arm'],rule=chosen['rule'],seed=studies[0]['seed'],weights=studies[0]['models'],
                screen_sources=[key(s) for s in studies],uncertainty=key(uncertainty),
                raw_eligible=eligible,reasons=reasons,eligible_ranking=ranking,gate_sha=rules,
                operating=COUNTRY_SHA,first_seed_only=True,challenge_used=False)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('repeats',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('trials',nargs='+',type=Path)
    args=ap.parse_args()
    summary=rank([read(p) for p in args.trials],read(args.repeats))
    save(args.out,summary)
    print('Nominee',summary['arm'],summary['rule'],summary['raw_eligible'],digest(args.out))
