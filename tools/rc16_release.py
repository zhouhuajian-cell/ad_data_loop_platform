"""Conservative release sign correction on 64x64 BGR crops. CPU only."""
from pathlib import Path
import hashlib
from functools import lru_cache
import numpy as np

WEIGHT = '1b3ff49b96730cd011fe00e4b186ea2dd78572aeafd54745c34c2a37e3069179'
ROOT=Path('/data/models/tsr_sign_global/runs/rc15-20261229/release16')
CLASSES=('Other','E_SIGN_ALL_RESTRICTIONS_END','E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL','non_speed')
POSSIBLE={'Other','E_SIGN_REGULATED_ZONE_END','max_speed','E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE'}


def model():
    import torch.nn as nn
    def c(a,b,k=3,s=1):
        return nn.Sequential(nn.Conv2d(a,b,k,s,k//2,bias=False),nn.BatchNorm2d(b),nn.SiLU())
    return nn.Sequential(c(3,24,5,2),c(24,32,3,2),c(32,40),c(40,64,3,2),c(64,80),c(80,96,3,2),
                         nn.AdaptiveAvgPool2d(1),nn.Flatten(),nn.Dropout(.15),nn.Linear(96,4))


def tensor(a):
    import torch
    return torch.from_numpy(a).permute(0,3,1,2).float().div_(127.5).sub_(1.)


@lru_cache(maxsize=1)
def load(path,digest):
    import torch
    if hashlib.sha256(Path(path).read_bytes()).hexdigest()!=digest:raise ValueError('weight')
    state=torch.load(path,map_location='cpu',weights_only=True)
    if tuple(state['classes'])!=CLASSES:raise ValueError('class order')
    m=model()
    m.load_state_dict(state['weights'])
    return m.eval().to(memory_format=torch.channels_last)


def score(images,net):
    import torch
    if images.ndim!=4 or images.shape[1:]!=(64,64,3) or images.dtype!=np.uint8:
        raise ValueError('BGR input')
    if not len(images):return np.empty((0,4))
    with torch.inference_mode():
        return torch.cat([net(tensor(images[i:i+128].copy())).softmax(1) for i in range(0,len(images),128)]).numpy()


def decide(box,original,p):
    x,y,u,v=box
    if original not in POSSIBLE or min(u-x,v-y)<24 or not (.45<=(u-x)/(v-y)<=1.6):
        return original
    if p.shape!=(4,) or not np.isfinite(p).all() or (p<0).any() or abs(float(p.sum())-1)>.0001:
        raise ValueError('probabilities')
    idx=int(p.argmax())
    if idx and p[idx]>=.90:
        return CLASSES[idx]
    return original


def supported(box,original,p,a,b):
    """Both context scorers must be confident; the crop must support that class."""
    if original not in POSSIBLE:return original
    x,y,u,v=box
    if min(u-x,v-y)<24 or not .45<=(u-x)/(v-y)<=1.6:return original
    for v,n in ((p,4),(a,20),(b,20)):
        if v.shape!=(n,) or not np.isfinite(v).all() or v.min()<0 or abs(float(v.sum())-1)>.0001:
            raise ValueError('invalid evidence vector')
    for ci,wi in ((2,4),(3,2)):
        if (a[wi]>.50 and b[wi]>.50 and p[ci]>=.25 and
                int(np.argmax(p[1:]))+1==ci):
            return CLASSES[ci]
    return original


def refine(row,sc,style,labels,images,*,probe=False):
    if len(row['boxes'])!=len(labels) or len(labels)!=len(images):raise ValueError('count')
    result=list(labels)
    selected=[i for i,c in enumerate(labels) if c in POSSIBLE and min(row['boxes'][i][2]-row['boxes'][i][0],row['boxes'][i][3]-row['boxes'][i][1])>=24]
    if selected:
        z=score(np.asarray(images)[selected],load(ROOT/'release.pt',WEIGHT))
        for i,p in zip(selected,z):
            if probe:
                result[i]=decide(row['boxes'][i],labels[i],p)
            else:
                result[i]=supported(row['boxes'][i],labels[i],p,sc['weak0'][i],sc['weak1'][i])
    return result
