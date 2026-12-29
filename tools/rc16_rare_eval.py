"""Read only the RC15 development snapshots and reproduce specific historical counters."""
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from rc15_accept import ROOT, G, WEAK, datasets, styled, scored, take, iou, short_side, update, summarize
from rc16_rare import refine


def replay(split):
    if split not in ('site', 'extended', 'cal'):
        raise ValueError('only development panels')
    folders = ROOT/'cache'/split
    images = np.load(folders/'crop.npy',mmap_mode='r')
    styles = np.load(G/(split+'-style.npy'),mmap_mode='r')
    old = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    new = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    old_counts, new_counts = Counter(), Counter()
    at = 0
    for row, truth, sc in datasets(split) if split=='site' else scored(split):
        cc = row['country']
        boxes = row['boxes']
        n = len(boxes)
        emb = styles[at:at+n]
        original = styled(sc,boxes,emb,'guarded')
        replaced = refine(row,sc,emb,original,images[at:at+n])
        at += n
        prior = dict(zip(map(tuple,boxes),original))
        now = dict(zip(map(tuple,boxes),replaced))
        det = row['J'] if split=='site' else take(row,'large',.64).copy()
        if split != 'site':
            for b,q in row['J']:
                if prior[tuple(b)] not in WEAK or short_side(b)<24 or q<.55:continue
                ov,j=max(((iou(b,r),i)for i,(r,_) in enumerate(det)),default=(0.,-1))
                if ov<.40:det.append([b,.01*q])
                elif ov>=.60 and prior[tuple(det[j][0])]=='Other':det[j]=[b,det[j][1]]
        update(truth,det,prior,old[cc],old_counts)
        update(truth,det,now,new[cc],new_counts)
    if at != len(images) or at != len(styles):
        raise ValueError('alignment')
    before, after = summarize(old), summarize(new)
    if before['all']['combined']['DETECT'] != after['all']['combined']['DETECT']:
        raise ValueError('detector changed')
    expected = {'site':(6666,9,55,7,7), 'extended':(90,73,51,51,51)}
    r = before['all']['combined']['RARE']
    if split in expected and (old_counts['frames'],r['gt'],r['pred'],r['tp_gt'],r['tp_pred']) != expected[split]:
        raise ValueError((split,old_counts['frames'],r))
    print(split,old_counts['frames'],flush=True)
    for cc in ['all','AT','CZ']:
        if cc not in before: continue
        for k in (['RARE','BUSINESS']+sorted(WEAK) if cc=='all' else ['RARE']):
            print(cc,k,[(v['tp_gt'],v['gt'],v['tp_pred'],v['pred']) for v in
                        (before[cc]['combined'][k],after[cc]['combined'][k])],flush=True)
    return dict(n=old_counts['frames'],before=before,after=after)


if __name__=='__main__':
    out=ROOT/'rare16'
    if not (out==out.resolve()==Path.cwd() and out.stat().st_dev==ROOT.stat().st_dev and
            not os.environ.get('CUDA_VISIBLE_DEVICES') and len(os.sched_getaffinity(0))<=3 and
            Path(os.environ['HOME'])==out==Path(os.environ['TMPDIR'])):
        raise ValueError('need private CPU environment')
    result={k:replay(k) for k in ('site','extended','cal')}
    pin=hashlib.sha256((out/'rc16_rare.py').read_bytes()).hexdigest()
    dest=out/('review-'+pin[:12]+'.json')
    blob=json.dumps(result,sort_keys=True).encode('utf8')
    if dest.exists():
        if dest.read_bytes()!=blob:
            raise ValueError('existing result differs')
    else:
        with dest.open('xb') as f:f.write(blob)
    print('saved',dest,pin)
