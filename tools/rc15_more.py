"""Freeze time-controlled diagnostics and non-site weak-class annotated panels."""
from rc15_freeze import *
from rc15_samples import WEAK
import gzip


def build():
    local()
    z=ROOT/'locked'
    road=[]
    for group,pin in [('', '020e73c0510d89d9e4f88bcf7e10e72deff064e79239557ba3d8454f33c50f5d'),
                      ('supplement','8c0245a8e0911ad1004ba3ec0ce0a37290e2eaf9ed3de5c7b8587e098927660d'),
                      ('supplement-at','7d3e47b052de101743467a3e76942957d74937eb2603b29fb7d1a4872ebafb4f')]:
        blob=(ROOT/'road'/group/'manifest.jsonl').read_bytes()
        check(sha(blob)==pin,'recording manifest')
        for t in map(json.loads,blob.splitlines()):
            road.append(dict(country=t['country'],sha=t['sha'],path=t['path']))
    check(len(road)==len(set(t['sha']for t in road))==240,'road images')
    save(z/'road.inputs',road)
    old={r['sha'] for r in map(json.loads,(OLD/'panels1/site.jsonl').read_bytes().splitlines())}
    cal={r['sha'] for r in map(json.loads,(OLD/'panels1/calibration.jsonl').read_bytes().splitlines())}
    val=json.loads(gzip.decompress((SIGN/'joint14/val-geometry.gz').read_bytes()))['rows']
    novel=[]
    for s,items in val.items():
        if s not in old and any(t[1] in WEAK for t in items):novel.append(s)
    raw={r['sha']:r for r in map(json.loads,(SIGN/'sign-data/val.jsonl').read_bytes().splitlines())}
    info={k:{x:raw[k][x] for x in ('sha','path','country')} for k in novel}
    save(z/'extended.inputs',list(info.values()))
    save(z/'extended.json',[dict(info[s],gt=val[s],ignore=[],calibration=s in cal)for s in novel])
    print('road',len(road),'extended',len(novel),len(set(novel)&cal))
    tracks=[dict(sha=f['sha'],country=e['country'],path=str(ROOT/'real/frames'/(f['sha']+'.jpg'))) for e in read(ROOT/'real/events.json') for f in e['frames']]
    save(z/'mine.inputs',tracks)
    check(not set(r['sha']for r in tracks).intersection({r['sha']for r in road}|set(novel)|old),'overlap')
    print('tracking',len(tracks))


if __name__=='__main__':build()
