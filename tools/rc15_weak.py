"""CPU specialist for the weak speed, zone and move-off classes.

Input is BGR uint8 HWC, original pixel xyxy and a previous semantic result.
Weights and labels are local artifacts. No file or group metadata enters forward().
"""
from pathlib import Path
import math

import numpy as np

if __package__:
    from .rc15_weak_data import LABELS, context, edge, check, digest
else:
    from rc15_weak_data import LABELS, context, edge, check, digest


def model():
    from torch import nn
    def conv(x,y,s=1):
        return nn.Sequential(nn.Conv2d(x,y,3,s,1,bias=False),
                             nn.BatchNorm2d(y),nn.SiLU())
    return nn.Sequential(
        conv(3,24,2),conv(24,24),conv(24,40,2),
        conv(40,40),conv(40,64,2),conv(64,72),
        conv(72,96,2),conv(96,128),
        nn.AdaptiveAvgPool2d(1),nn.Flatten(),nn.Dropout(.16),
        nn.Linear(128,len(LABELS)))


def tensors(images, augment=False, weak_targets=None, scale=1.0):
    import torch
    from torch.nn import functional as F
    x=torch.from_numpy(images).permute(0,3,1,2).float()/127.5-1
    n=len(x)
    grids=torch.zeros(n,2,3)
    # Retain context outside the original box. Include detector-style truncation.
    if augment:
        grids[:,0,0]=.77+torch.rand(n)*.22
        grids[:,1,1]=.77+torch.rand(n)*.22
        grids[:,:,2]=(torch.rand(n,2)-.5)*.14
        choice=weak_targets & (torch.rand(n)<.6)
        grids[choice,1,1]*=.68+.29*torch.rand(int(choice.sum()))
        grids[choice,1,2]+=(torch.rand(int(choice.sum()))-.5)*.28
    else:
        grids[:,0,0]=.90*scale
        grids[:,1,1]=.90*scale
    grid=F.affine_grid(grids,(n,3,48,48),align_corners=False)
    x=F.grid_sample(x,grid,mode='bilinear',padding_mode='border',align_corners=False)
    if augment:
        x=x*(.78+.44*torch.rand(n,1,1,1))+(torch.rand(n,1,1,1)-.5)*.42
        x=x+(torch.rand(n,3,1,1)-.5)*.16
        if torch.rand(1)<.16:
            x=F.avg_pool2d(x,3,1,1)
    return x.contiguous(memory_format=torch.channels_last)


def commit_label(original,candidate,prob,original_prob,second,mode='conservative'):
    """Return a transparent, confidence-gated diagnostic candidate."""
    check(mode in ('conservative','explore','speed'),'mode')
    check(not isinstance(original_prob,(bool,np.bool_)) and
          math.isfinite(original_prob) and 0<=original_prob<=1,'original confidence')
    check(all(math.isfinite(x) and 0<=x<=1 for x in (prob,second)),'candidate confidence')
    if original==candidate or original not in LABELS or candidate not in LABELS or candidate=='Other':
        return original, 'preserve'
    if mode=='speed' and not (original=='max_speed' and candidate in LABELS[2:5]):
        return original,'outside_speed'
    if mode=='explore':
        allow=prob>=.70 and prob-second>=.35
    else:
        low_prior=candidate in (LABELS[5],LABELS[8],LABELS[10])
        cutoff=.97 if original=='Other' or low_prior else .90
        allow=prob>=cutoff and prob-second>=.55 and (original_prob<.96 or prob>=.98)
    return (candidate,'candidate') if allow else (original,'uncertain')


class Expert:
    def __init__(self, weights, sha256):
        import torch
        weights=Path(weights)
        check(digest(weights)==sha256,'checkpoint digest')
        saved=torch.load(weights,map_location='cpu',weights_only=True)
        check(saved['labels']==LABELS,'class order')
        self.model=model()
        self.model.load_state_dict(saved['weights'])
        self.model.eval().to(memory_format=torch.channels_last)
        self.sha=sha256

    def predict(self, image, box, country, original, original_confidence, mode='conservative'):
        import torch
        check(isinstance(image,np.ndarray) and image.ndim==3 and image.dtype==np.uint8 and
              image.shape[2]==3,'BGR image')
        x,y,u,v=box
        check(0<=x<u<=image.shape[1] and 0<=y<v<=image.shape[0],'box')
        check(original and isinstance(country,str) and len(country)==2 and country.isalpha(),'metadata')
        check(not isinstance(original_confidence,(bool,np.bool_)) and
              math.isfinite(original_confidence) and 0<=original_confidence<=1,'confidence')
        out=dict(code=original,original=original,country=country,model=self.sha,
                 original_confidence=float(original_confidence),mode=mode,reason='outside_scope')
        if edge(box)<24 or original not in LABELS:
            return out
        with torch.inference_mode():
            tile=np.stack([context(image,box)])
            probs=self.model(tensors(tile)).softmax(1)[0]
            scores,indices=probs.topk(2)
        a,b=map(float,scores)
        raw=LABELS[int(indices[0])]
        new,reason=commit_label(original,raw,a,original_confidence,b,mode)
        return dict(out,code=new,reason=reason,expert_label=raw,confidence=a,
                    runner_up=LABELS[int(indices[1])],runner_up_confidence=b)
