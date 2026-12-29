"""Second train-only fit adds more real non-target background without relabeling any example."""
import json
import random
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from rc15_weak_data import OUT,WIDTH,LABELS,check,check_host,digest,load_rows,edge,read_img


def main():
    check_host()
    check(digest(OUT/'train.json')=='f246b7c15042bd6dbc2b152298fac13afe85aa096b502a906855441c133e7266','train identity')
    selected=json.loads((OUT/'train.json').read_bytes())
    exclusion={(r['sha'],tuple(r['box'])) for r in selected}
    tr=load_rows('train')
    hold=load_rows('val')
    check(not {r['sha']for r in tr}.intersection(r['sha']for r in hold),'input leakage')
    check(not {r['group']for r in tr}.intersection(r['group']for r in hold),'route leakage')
    keep=[r for r in tr if r['code']=='Other' and 24<=edge(r['box'])<=180
          and (r['sha'],tuple(r['box']))not in exclusion]
    rng=random.Random(15018)
    rng.shuffle(keep)
    by=defaultdict(list)
    for r in keep[:7200]:
        by[r['sha']].append(r)
    jobs=list(by.items())
    out=OUT/'distractors.npy'
    check(not out.exists(),'new destination')
    arr=np.lib.format.open_memmap(str(out),mode='w+',dtype=np.uint8,shape=(7200,WIDTH,WIDTH,3))
    rows=[]
    start=time.monotonic()
    with ThreadPoolExecutor(2)as pool:
        for i in range(0,len(jobs),64):
            batch=jobs[i:i+64]
            for (_,items),views in zip(batch,pool.map(read_img,batch)):
                for t,v in zip(items,views):
                    arr[len(rows)]=v
                    rows.append({k:v for k,v in t.items()if k!='path'})
            if i%1024==0:print(i,len(jobs),round(time.monotonic()-start,1))
    arr.flush()
    check(len(rows)==7200,'coverage')
    info=OUT/'distractors.json'
    with info.open('x') as f:json.dump(rows,f)
    print('done',len(rows),digest(info))


if __name__=='__main__':
    main()
