"""Freeze and fit V4 proposal heads. Only V3 training sources and reviewed external regions."""
import collections
import hashlib
import json
import random
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
import cv2
import numpy as np

from tsr_country import digest
from tsr_geometry import bounds
from tsr_v4_faces import Encoder, KINDS, crop, fit, evidence
from tsr_training_guard import training_lease

DINO=Path('/opt/ue5_releases/ae5cc6c-1797910931064/models')
SOURCE_PIN='90a059734f249f66c9e22871d2953cb4be5e90a0614d6621301129e1d960a18b'
TEST_PIN='6ef6139a9cba668cfdd8ab963a23110f2a2a58ca1435c7116c3e9c9c8a558fe5'


def read(f):
    return json.loads(Path(f).read_bytes())


def freeze(v):
    assert digest(v/'sources.json')==SOURCE_PIN and digest(v/'holdout-all/test.json')==TEST_PIN
    held={r['sha'] for rows in read(v/'holdout-all/test.json').values() for r in rows}
    train=collections.defaultdict(list)
    for key,item in read(v/'sources.json')['selected'].items():
        if item['split']=='train':
            assert key not in held and item['country']!='RO'
            train[item['country']].append(key)
        else:
            held.add(key)
    selected={}
    for cc,keys in sorted(train.items()):
        keys.sort(key=lambda k:hashlib.sha256(('v4-'+k).encode()).digest())
        for i,k in enumerate(keys[:560]):
            selected[k]=dict(country=cc,subset="dev" if i<min(60,len(keys)//6) else "train")
    return selected,held


def load_frames(v,subset):
    selected,_=freeze(v)
    src=read(v/'sources.json')['selected']
    for k,meta in selected.items():
        if meta['subset']!=subset:
            continue
        path=v/'raw'/src[k]['path']
        assert digest(path)==k
        im=cv2.imread(str(path))
        height,width=im.shape[:2]
        boxes=[bounds(o.attrib,width,height) for o in ET.parse(path.with_suffix('.xml')).findall('.//TrafficSign/Object')]
        yield k,im,[list(b) for b in boxes if min(b[2]-b[0],b[3]-b[1])>=8]


def edges(v):
    from tsr_v4_edges import fit as fit_edges
    stats=fit_edges(((im,boxes) for k,im,boxes in load_frames(v,'train')),Path("edges.npz"))
    Path("edge-fit.json").write_text(json.dumps(stats))
    print(stats)


def encode(v):
    import torch
    from tsr_v3_mine import free
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(.28)
    net=Encoder(DINO,"cuda")
    selected,held=freeze(v)
    Path('selected.json').write_text(json.dumps(selected))
    def collect(items,name):
        records=[];vec=[];batch=[]
        for k,patch,label,idx in items:
            batch.append(patch)
            records.append((k,label,idx))
            if len(batch)==64:
                if free()<2400:
                    raise RuntimeError('GPU reserve')
                vec.append(net.encode(batch))
                batch=[]
                if len(records)%1024==0:
                    print(name,len(records),flush=True)
        if batch:
            vec.append(net.encode(batch))
        np.save(name+'.npy',np.concatenate(vec))
        Path(name+'.json').write_text(json.dumps(records))
    def positive():
        rng=random.Random(20261226)
        for k,im,boxes in load_frames(v,'train'):
            rng.shuffle(boxes)
            for box in boxes[:2]:
                yield k,crop(im,box),"front",-1
    def negatives():
        known={item["index"]:item for item in read(v/'weak.json')}
        for i,line in enumerate((v/'mined.jsonl').read_text().splitlines()):
            name,box=json.loads(line)
            path=Path(name)
            k=digest(path)
            if k in held or k in selected:
                raise ValueError("external candidate overlap")
            if i in known:
                assert known[i]["sha"]==k and known[i]["proposal"]==box
            yield k,crop(cv2.imread(str(path)),box[:4]),known.get(i,{}).get("kind","unknown"),i
    collect(positive(),'front')
    collect(negatives(),'regions')


def train(extra=None):
    a,b=read("front.json"),read("regions.json")
    x=np.concatenate([np.load('front.npy'),np.load('regions.npy')])
    if extra:
        for i,label in read(extra).items():
            assert b[int(i)][2]==int(i) and b[int(i)][1]=='unknown'
            b[int(i)][1]=label
    records=a+b
    y=np.array([KINDS.index(row[1]) if row[1] in KINDS else -1 for row in records])
    use=y>=0
    def hold(key):
        return int(hashlib.sha256(('gate-'+key).encode()).hexdigest()[:6],16)%5==0
    val=np.array([hold(row[0]) for row in records]) & use
    train_mask=use & ~val
    params=fit(x[train_mask],y[train_mask])
    scores=evidence(x,params)
    np.savez('faces.npz',**params)
    np.save("proposal-scores.npy",scores[len(a):])
    Path('supervision.json').write_text(json.dumps([dict(sha=key,kind=label,index=idx,subset="dev" if hold(key) else "train")
            for key,label,idx in records if label in KINDS]))
    for i,kind in enumerate(KINDS):
        values=scores[val & (y==i)]
        margin=values[:,0]-values[:,1:].max(1)
        print(kind,sum(train_mask&(y==i)),len(values),np.bincount(values.argmax(1),minlength=4),
              np.round(np.percentile(margin,[0,1,3,10,50,90,100]),3) if len(values) else '-')


if __name__=="__main__":
    cv2.setNumThreads(1)
    action=sys.argv[1];base=Path(sys.argv[2])
    if action=="edges":
        edges(base)
    elif action=="encode":
        with training_lease():
            encode(base)
        train()
    elif action=="train":
        train(sys.argv[3])
    else:
        raise ValueError(action)
