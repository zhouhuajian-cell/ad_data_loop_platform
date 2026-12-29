"""Offline RO traffic volume after removing all 600 reserved frames. No pixel access."""
import hashlib
import json
from pathlib import Path

from rc11_priority import RULES, route
from rc11_split_audit import P1, checked, check, STAMP

INDEX='a11d4705349e5594b763a8bd8ca782569907f9cf83cb2e3c7124f7c369df626f'
JOB='890de4a3a0d44535826c9caf53492da4'
VERSION='rc10m-front-v1-4178ea42ca6b-acb72cb22996'


def classify(row,name):
    selected = []
    for hit in row.get('hits',[]):
        check(hit['source']==VERSION and hit['score']>=.89,'wrong RO campaign')
        if route(hit['box'],hit['score'],.89,name)=='priority':
            selected.append(hit)
    n = sum(int(x['usable']) for x in selected)
    return [int(bool(selected)),len(selected),int(n>0),n]


def run():
    root=P1/'scan'
    index=checked(root/'complete.json',INDEX)
    blocked=set(checked(P1/'suppress-samples.json',STAMP['blind_digest_list']))
    check(len(blocked)==600 and index['done']==index['total']==24715,'snapshot size')
    samples=[]
    excluded=0
    for name,pin in sorted(index['parts'].items()):
        check(Path(name).name==name and name.startswith('part-'),'unsafe part')
        for row in checked(root/name,pin):
            check(row['job']==JOB,'wrong campaign')
            if row.get('sha256') in blocked:
                excluded+=1
                continue
            if row['state']!='excluded':
                samples.append(row)
    check(excluded==600 and len(samples)==20342,'exclusion count')
    totals={}
    for name in RULES:
        sums=[sum(col) for col in zip(*(classify(r,name) for r in samples))]
        totals[name]=dict(zip(('images','boxes','simulation_images','simulation_boxes'),sums))
    check(totals['preserve']==dict(images=7887,boxes=18773,simulation_images=1888,simulation_boxes=2217),
          'control coverage')
    report=dict(scan=INDEX,samples=len(samples),blind_excluded=excluded,cut=.89,detector=VERSION,
                gate_sha=hashlib.sha256(Path(__file__).with_name('rc11_priority.py').read_bytes()).hexdigest(),
                totals=totals)
    path=Path('run/volume.json').resolve()
    check(path.parent==Path('/data/models/tsr_sign_global/runs/rc11_ro_20261229/evaluation/run'),'local only')
    if not path.exists():
        with path.open('x')as f:
            json.dump(report,f,sort_keys=True)
    check(json.loads(path.read_bytes())==report,'output drift')
    print('verified',totals['preserve'],totals['large16'])


if __name__=='__main__':
    run()
