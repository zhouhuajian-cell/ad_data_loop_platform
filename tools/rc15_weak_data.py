"""Build RC15 auxiliary training data and frozen RC14-P proposal inputs on isolated local disk."""
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip
import hashlib
import json
import os
import random
import sys
import time

import cv2
import numpy as np

OUT = Path('/data/models/tsr_sign_global/runs/rc15-20261229/weak')
ROOT = OUT.parents[1]
RAW = ROOT / 'v3-ro-20261226/raw'
SRC = ROOT / 'rc12_small_20261229'
A = SRC / 'joint14'
INPUT = SRC / 'sign-data'
SEED = 15017
WIDTH = 88
LABELS = [
    'Other', 'max_speed', 'non_speed', 'E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE',
    'E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL', 'E_SIGN_CITY_LIMIT',
    'E_SIGN_CITY_LIMIT_CANCEL', 'E_SIGN_BICYCLE_STREET_START', 'E_SIGN_BICYCLE_STREET_END',
    'E_SIGN_PEDESTRIAN_ZONE_START', 'E_SIGN_PEDESTRIAN_ZONE_END',
    'E_SIGN_GUIDE_HIGHWAY_START', 'E_SIGN_GUIDE_HIGHWAY_END',
    'E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_START','E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END',
    'E_SIGN_ALL_RESTRICTIONS_END', 'E_SIGN_REGULATED_ZONE_START','E_SIGN_REGULATED_ZONE_END',
    'E_SIGN_RESIDENTIAL_ZONE_START','E_SIGN_RESIDENTIAL_ZONE_END'
]


def check(cond, msg):
    if not cond:
        raise ValueError(msg)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_host():
    check(Path.cwd() == OUT == OUT.resolve(), 'private local disk only')
    check(all(p.resolve() == p and p.stat().st_dev == OUT.stat().st_dev for p in (SRC, RAW, INPUT, A)), 'inputs')
    check(os.environ['HOME']==os.environ['TMPDIR']==str(OUT) and os.getenv('CUDA_VISIBLE_DEVICES')=='', 'CPU isolated')
    check(len(os.sched_getaffinity(0))<=3,'CPU allocation')
    cv2.setNumThreads(1)
    os.umask(0o077)


def edge(b):
    return min(b[2]-b[0],b[3]-b[1])


def context(im,box):
    x,y,u,v=box
    w=max(1,u-x);h=max(1,v-y)
    a,c=max(0,int(x-.50*w)),max(0,int(y-.62*h))
    r,b=min(im.shape[1],int(u+.50*w+.999)),min(im.shape[0],int(v+.62*h+.999))
    return cv2.resize(im[c:b,a:r],(WIDTH,WIDTH),interpolation=cv2.INTER_LINEAR)


def read_img(pair):
    sid,items=pair
    f=Path(items[0]['path'])
    check(f.resolve()==f and RAW in f.parents and f.stat().st_dev==OUT.stat().st_dev,'raw path')
    raw=f.read_bytes()
    check(hashlib.sha256(raw).hexdigest()==sid,'image hash')
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
    return [context(im,t['box']) for t in items]


def load_rows(split):
    path=INPUT/(split+'.jsonl')
    info=json.loads((SRC/'sign/cache/ready.json').read_bytes())
    check(digest(path)==info['sha'][split], 'index hash')
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def train_rows():
    rng=random.Random(SEED)
    rows=load_rows('train')
    val=load_rows('val')
    check(not {r['sha'] for r in rows}.intersection(r['sha'] for r in val), 'sha partition')
    check(not {r['group'] for r in rows}.intersection(r['group'] for r in val), 'directory partition')
    by=defaultdict(list)
    for r in rows:
        if edge(r['box'])>=17:
            by[r['code'] if r['code'] in LABELS else 'Other'].append(r)
    selected=[]
    for code in LABELS:
        n={'max_speed':3000,'Other':5400}.get(code,1500)
        g=by[code]
        rng.shuffle(g)
        selected.extend(g[:n])
    print('train selected', len(selected), dict(Counter(r['code'] for r in selected)))
    return selected


def eval_rows():
    val=load_rows('val')
    paths={r['sha']:r['path'] for r in val}
    source=A/'inputs.gz'
    check(digest(source)=='8b4ac3702c833ee5fc06deacb8df1d11e992f50e2fd7bab158a1d11898e604eb','frozen detections')
    records=[]
    for sid,cc,m,j,e in map(json.loads,gzip.open(source)):
        records.extend(dict(sha=sid,box=b,path=paths[sid],country=cc) for b,s in j if edge(b)>=20)
    return records


def build(part):
    start=time.monotonic()
    by=defaultdict(list)
    for t in train_rows() if part=='train' else eval_rows():
        by[t['sha']].append(t)
    out=OUT/(part+'.npy')
    info=OUT/(part+'.json')
    check(not out.exists() and not info.exists(),'fresh directory')
    rows=[]
    n=sum(len(g)for g in by.values())
    arr=np.lib.format.open_memmap(str(out),mode='w+',dtype=np.uint8,shape=(n,WIDTH,WIDTH,3))
    print(part,n,len(by))
    jobs=list(by.items())
    with ThreadPoolExecutor(2) as pool:
        for i in range(0,len(jobs),60):
            batch=jobs[i:i+60]
            for (_,items),patches in zip(batch,pool.map(read_img,batch)):
                for t,v in zip(items,patches):
                    arr[len(rows)]=v
                    rows.append({k:v for k,v in t.items() if k!='path'})
            if i%600==0:
                print(part,i,len(jobs),round(time.monotonic()-start,1))
    check(len(rows)==n,'missing rows')
    arr.flush()
    with info.open('x') as f:json.dump(rows,f,separators=(',',':'))
    print(part,'done',n,digest(info))


if __name__=='__main__':
    check_host()
    for name in sys.argv[1:]:
        check(name in ('train','eval'),'mode')
        build(name)
