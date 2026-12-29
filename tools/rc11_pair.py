"""Generate an original-appearance negative control with the exact same sampling and supervision."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys

from rc11_common import R, P, PACKAGE, check, digest, isolate, key, read_ro, save, verified

ARMS = ('E','F')
CONTROL = {'E':'C','F':'D'}
PINS = {
    'audit': 'a6de92c802cfea85f272fd6109ff023e4ee84b05a1ebf245c64a568aeb909a2b',
    'subset': '3b66f0c63b3ca243b2c48b1d8fa4bf8882892ad4f7e3eaec2528f9350c76f839',
    'C': '61a4372d6c39984106988806290886af4852f6caf5c8042e420f9525fbcb0479',
    'D': '3ee181d4f798ab968d4df6f544fc2e99a58f1ca465a87da01b87482950761615',
}
SOURCE = Path(__file__).resolve()


def bounds(box,w,h):
    x1,y1,x2,y2 = box
    check(0<=x1<x2<=w and 0<=y1<y2<=h,'bad replacement geometry')
    return [max(0,(x1//16-1)*16),max(0,(y1//16-1)*16),
            min(w,((x2+15)//16+1)*16),min(h,((y2+15)//16+1)*16)]


def make_patch(job):
    import cv2
    import numpy as np
    target,row = job
    sid = target['source']
    check(row['sha']==sid and row['image_sha']==target['sha'] and row['target']==target['target'],
          'unbound conditional target')
    w,h = row['size']
    cx,cy,bw,bh = row['bbox']
    check([round(x) for x in [(cx-bw/2)*w,(cy-bh/2)*h,(cx+bw/2)*w,(cy+bh/2)*h]]==target['rect'],
          'changed label')
    def decode(data):
        im = cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
        check(im.shape==(h,w,3),'image dimension')
        return im
    orig = decode(verified(P/'truth/tasks'/(sid+'.image'),sid))
    rendered = decode(verified(PACKAGE/(sid+'.jpg'),target['sha']))
    ok,encoded = cv2.imencode('.jpg',orig,[cv2.IMWRITE_JPEG_QUALITY,95])
    check(ok,'JPEG control')
    neutral = decode(encoded)
    x1,y1,x2,y2 = bounds(target['rect'],w,h)
    patch = neutral[y1:y2,x1:x2].copy()
    ok,encoded = cv2.imencode('.png',patch)
    check(ok,'patch encoding')
    binary = encoded.tobytes()
    file = R/'patches'/(sid+'.png')
    if not file.exists():
        tmp = file.with_suffix('.'+str(os.getpid())+'.part')
        tmp.write_bytes(binary)
        os.link(str(tmp),str(file))
        tmp.unlink()
    check(file.read_bytes()==binary,'existing patch mismatch')
    actual = rendered.copy()
    apply_patch(actual, binary, (x1,y1,x2,y2))
    diff = cv2.absdiff(actual,rendered).max(axis=2)
    changed = int((diff>=20).sum())
    diff[y1:y2,x1:x2] = 0
    check(not diff.any() and changed>0,'patch isolation')
    outside = cv2.absdiff(actual,neutral).max(axis=2)
    return dict(name=row['name'],region=[x1,y1,x2,y2],digest=digest(file),changed=changed,
                shape=row['shape'],max_external=int(outside.max()),external20=int((outside>=20).sum()))


def apply_patch(image,binary,region):
    import cv2
    import numpy as np
    x1,y1,x2,y2 = region
    h,w = image.shape[:2]
    check(0<=x1<x2<=w and 0<=y1<y2<=h,'invalid control region')
    pixels = cv2.imdecode(np.frombuffer(binary,np.uint8),cv2.IMREAD_COLOR)
    check(pixels.shape==(y2-y1,x2-x1,3),'patch dimensions')
    image[y1:y2,x1:x2] = pixels


def prepare(seed):
    isolate()
    import cv2
    cv2.setNumThreads(1)
    check(seed==20261229,'paired first seed only')
    audit = json.loads(verified(R.parent/'audit.json',PINS['audit']))
    sim = read_ro()
    check(key(sim)==audit['simulation'],'P1 drift')
    subset = json.loads(verified(R/'subset.json',PINS['subset']))['targets']
    check(len(subset)==419,'control count')
    jobs = [(x,sim['sim_'+x['source']]) for x in subset]
    with ThreadPoolExecutor(3) as pool:
        patches = {x['name']:x for x in pool.map(make_patch,jobs)}
    check(len(patches)==419,'duplicate control')
    save(R/'audit.json',audit)
    save(R/'patches.json',patches)
    root = R/('seed%d'%seed)
    root.mkdir(exist_ok=True)
    meta = dict(seed=seed,script=digest(SOURCE),source=key(audit),subset=PINS['subset'],
                patches=digest(R/'patches.json'),orders={},arms=CONTROL,formal_eligible=False)
    for arm,base in CONTROL.items():
        data = verified(R.parent/root.name/(base+'.json'),PINS[base])
        order = json.loads(data)
        for e in order:
            chosen = [n for n,i,slot in e if slot=='target']
            check(len(chosen)==1060 and len(set(chosen)&set(patches))==419,'counterfactual coverage')
        save(root/(arm+'.json'),order)
        check(digest(root/(arm+'.json'))==PINS[base],'changed order')
        meta['orders'][arm] = PINS[base]
    save(root/'schedule.json',meta)
    summary = dict(shapes=dict(Counter(x['shape'] for x in patches.values())),
                   min_changes=min(x['changed'] for x in patches.values()),
                   max_external=max(x['max_external'] for x in patches.values()),
                   frames_external20=sum(x['external20']>0 for x in patches.values()),
                   patches=meta['patches'],schedule=digest(root/'schedule.json'))
    save(R/'paired.json',summary)
    print(summary)


def register(sim,seed):
    check(seed==20261229,'only first seed')
    meta = json.loads((R/('seed%d'%seed)/'schedule.json').read_bytes())
    check(meta['script']==digest(SOURCE) and meta['subset']==PINS['subset'] and
          meta['orders']=={a:PINS[c] for a,c in CONTROL.items()}, 'counterfactual drift')
    lookup = json.loads(verified(R/'patches.json',meta['patches']))
    selected = json.loads(verified(R/'subset.json',PINS['subset']))['targets']
    check(len(lookup)==419 and set(lookup)=={'sim_'+x['source'] for x in selected},'subset drift')
    for name,info in lookup.items():
        sim[name] = dict(sim[name],kind='restored',control=info)
    return meta['patches']


if __name__=='__main__':
    prepare(int(sys.argv[1]))
