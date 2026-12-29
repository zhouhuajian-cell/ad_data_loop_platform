"""Audit historical clock overlap. This table overrides provisional recording flags."""
from collections import Counter,defaultdict
from rc15_road import M,OUT,require,history,distance,environment,digest
from rc15_road_extra import fingerprint
from pathlib import Path
import json


def windows(inventory):
    bounds={}
    for clip in inventory:
        group,t=clip['group'],clip['start']
        first=t-60*int(Path(clip['path']).name.rsplit('_',1)[1])
        lo,hi=bounds.get(group,(first,t+60))
        require(first==lo,'clip identity')
        bounds[group]=(lo,max(hi,t+60))
    return bounds


def run():
    environment()
    old,seen,blocked,recorded=history()
    clocks=defaultdict(list)
    ledger=(M/'tsr-recovery-rc8-20261227/gt02/ledger.jsonl').read_bytes()
    require(digest(ledger)=='a3dfc7cfc47bc7e64c9a0b5d9394008a32c814d912015bb817ffee581f0c19c8','GT version')
    for r in map(json.loads,ledger.splitlines()):
        if r['country'] in ('AT','CZ') and r['status']=='train':
            clocks[r['country']].append(float(Path(r['path']).stem))
    inventory=json.loads((OUT/'inventory.json').read_bytes())
    bounds=windows(inventory)
    bank=[];counts=Counter();audit=[]
    for name in ('manifest.jsonl','supplement/manifest.jsonl','supplement-at/manifest.jsonl'):
        p=OUT/name
        source=p.read_bytes()
        header=digest(source)
        for r in map(json.loads,source.splitlines()):
            path=Path(r['path'])
            require(OUT in path.parents and path.resolve()==path,'export path')
            body=path.read_bytes()
            pix,dh=fingerprint(body)
            require(pix==r['pixel_sha'] and digest(body)==r['sha'] and
                    not {pix,r['sha'],digest(r['source'].encode())}&seen,'overlap')
            seen.update([pix,r['sha']])
            bank.append((r['sha'],dh))
            cc=r['country']
            g=r['group']
            if name=='manifest.jsonl':
                lo,hi=bounds[g]
                overlap=sum(lo<=t<=hi for t in clocks[cc])
                require(distance(old,r['time'])>60 and r['clip'].lower() not in blocked,'margin')
                reason='recording_interval_overlaps_train' if overlap else 'unverified_route'
            else:
                lo=hi=overlap=None
                reason='alternate_sensor_clock_unverified'
            counts[cc+'-'+reason]+=1
            audit.append(dict(sha=r['sha'],country=cc,group=g,batch=r.get('batch'),
                              manifest=name,manifest_sha=header,train_times_in_interval=overlap,
                              interval_start=lo,interval_end=hi,role=reason,independent_recording=False,
                              training=False,release_evidence=False))
    require(len(audit)==len({v['sha'] for v in audit})==240,'coverage')
    for r in audit:
        a=next(h for sha,h in bank if sha==r['sha'])
        r['min_dhash256']=min(bin(a^h).count('1') for sha,h in bank if sha!=r['sha'])
    dest=OUT/'recording_audit.jsonl'
    with dest.open('x')as f:
        for row in audit:print(json.dumps(row,sort_keys=True),file=f)
    print(dict(counts),'min distance',min(r['min_dhash256'] for r in audit),digest(dest.read_bytes()))


if __name__=='__main__':run()
