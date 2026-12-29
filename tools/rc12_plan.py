"""Fixed count real hard replay versus matched small-sign degradation, no test mining."""
from pathlib import Path
from collections import Counter
import random,json
from rc11_common import R,M,check,read_train,read_real,verified,digest,key,save,isolate,check_exclusion

NEG='e1ac33abd02032c59356bb0adfb989d8939d53ea8831752ce302a421bdae9f9f'
HARD='927cb66f756a35fee2e2f8488e580a04b61f441db29faeb3f5936845d226122a'


def simulations(rows,verify=False):
    out={}
    for raw in (R/'sim/rows.jsonl').read_bytes().splitlines():
        r=json.loads(raw)
        src=rows[r['parent']]
        check(src['kind']=='full' and src['split']=='train' and r['country']==src['country'] and
              r['name']=='sim12_'+r['image_sha'] and 0<r['edge']<24 and r['kind']=='sim12',
              'unbound simulated input')
        check(len(r['targets'])==src['boxes']>0,'target loss')
        if verify:
            check(read_real(src)[1]==r['targets'],'changed labels')
            verified(R/'sim/images'/(r['name']+'.jpg'),r['image_sha'])
        r.update(sha=src['sha'],boxes=src['boxes'])
        out[r['name']]=r
    check(len(out)==len({r['sha'] for r in out.values()})==2600,'sample count')
    return out


def main():
    isolate()
    rows,_=read_train()
    sims=simulations(rows,True)
    check_exclusion(rows,{})
    check_exclusion({},sims)
    neg=json.loads(verified(R/'neg/approved.json',NEG))['names']
    check(len(neg)==len(set(neg))==43 and all(rows[n]['kind']=='negative' for n in neg),'negative set')
    difficulty=json.loads((M/'rc11_ro_20261229/mine/all.json').read_bytes())
    check(key(difficulty)==HARD,'hard manifest')
    hard=[r['name'] for r in difficulty if not r['negative'] and 10<=r.get('edge',100)<24 and r.get('conf',1)<.45]
    core=[n for n,r in rows.items() if r['kind']=='full']
    tiny=[n for n,r in rows.items() if r['kind']=='tile' and r.get('bucket') in ('<8','8-16','8-12')]
    if len(tiny)<1500:
        tiny=[n for n,r in rows.items() if r['kind']=='tile']
    seed=20261229
    rng=random.Random(seed)
    sim_names=sorted(sims)
    rng.shuffle(sim_names)
    nh=min(len(hard),2600)
    check(nh>300,'insufficient real small signs')
    cases=rng.sample(hard,nh)+rng.sample(tiny,1800)+rng.sample(core,9430-nh-1800)
    total=cases+neg*6+sim_names
    rng.shuffle(total)
    check(len(total)==12288,'training budget')
    audit=dict(simulation=key(sims),negatives=NEG,hard=HARD,small_real=nh,tiles=1800,
               hard_source=key(hard),sim_count=2600,negative_exposures=len(neg)*6,seed=seed,
               types=dict(Counter(r['mode'] for r in sims.values())),validation_only=True)
    save(R/'audit.json',audit)
    root=R/'seed20261229'
    root.mkdir(exist_ok=True)
    meta=dict(seed=seed,source=key(audit),script=digest(Path(__file__)),orders={})
    for arm in ['H','S']:
        inputs=[(sims[n]['parent'] if n in sims and arm=='H' else n,-1,'core') for n in total]
        path=root/(arm+'.json')
        save(path,[inputs[i:i+4096] for i in range(0,len(inputs),4096)])
        meta['orders'][arm]=digest(path)
    save(root/'schedule.json',meta)
    print(audit)


if __name__=='__main__':
    main()
