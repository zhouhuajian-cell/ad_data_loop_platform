"""Lightweight four-way proposal verifier on frozen local DINOv2 features."""
from pathlib import Path

import numpy as np

VERSION = "tsr-front-1.0-rc1"
KINDS = ("front", "rear", "ad", "junk")


def crop(bgr, box, pad=.16):
    import cv2
    h,w = bgr.shape[:2]
    x,y,r,b = box
    dx,dy = (r-x)*pad,(b-y)*pad
    area = bgr[max(0,round(y-dy)):min(h,round(b+dy)),max(0,round(x-dx)):min(w,round(r+dx))]
    if not area.size:
        raise ValueError("empty TSR proposal")
    return cv2.resize(area,(224,224),interpolation=cv2.INTER_CUBIC)[:,:,::-1].copy()


class Encoder:
    def __init__(self, path, device="cpu"):
        if __package__:
            from .perception_engine import local_face_encoder
        else:
            from perception_engine import local_face_encoder
        import torch
        self.device=device
        self.net=local_face_encoder(path,device)
        self.mean=torch.tensor([.485,.456,.406],device=device)
        self.std=torch.tensor([.229,.224,.225],device=device)

    def encode(self, crops):
        import torch
        from torch.nn.functional import normalize
        if not crops:
            return np.empty((0,768),np.float32)
        out=[]
        with torch.inference_mode():
            for i in range(0,len(crops),16):
                x=torch.as_tensor(np.stack(crops[i:i+16]),device=self.device).float()/255
                x=((x-self.mean)/self.std).permute(0,3,1,2).contiguous()
                tokens=self.net(pixel_values=x).last_hidden_state.float()
                a=normalize(tokens[:,0],dim=-1)
                b=normalize(tokens[:,1:].mean(1),dim=-1)
                out.append(normalize(torch.cat([a,b],dim=-1),dim=-1).cpu().numpy())
        return np.concatenate(out)


def fit(x,y):
    """Class-balanced regularized least squares, no executable model serialization."""
    if set(y)!=set(range(len(KINDS))) or not np.isfinite(x).all():
        raise ValueError("incomplete face supervision")
    weights=np.bincount(y)[y].astype(np.float64)**(-.75)
    weights/=weights.mean()
    mean=np.average(x,axis=0,weights=weights)
    design=np.column_stack([x-mean,np.ones(len(x))])
    labels=np.eye(len(KINDS))[y]
    reg=np.eye(design.shape[1])*.3
    reg[-1,-1]=0.
    coef=np.linalg.solve((design.T*weights)@design+reg,(design.T*weights)@labels)
    return dict(mean=mean.astype('f'),coef=coef.astype('f'),version=VERSION,kinds=KINDS)


def evidence(features, params):
    logits=(features-params["mean"])@params["coef"][:-1]+params["coef"][-1]
    if not np.isfinite(logits).all():
        raise ValueError("non-finite face score")
    return logits


class FaceVerifier:
    def __init__(self, path, backbone, device="cpu", rear=None):
        with np.load(Path(path),allow_pickle=False) as data:
            if str(data["version"])!=VERSION or tuple(data["kinds"])!=KINDS:
                raise ValueError("TSR verifier version mismatch")
            self.params={k:data[k] for k in ("mean","coef")}
        if self.params["mean"].shape!=(768,) or self.params["coef"].shape!=(769,4):
            raise ValueError("TSR verifier shape mismatch")
        self.rear=None
        if rear is not None:
            with np.load(Path(rear),allow_pickle=False) as parameters:
                self.rear=parameters["linear"]
                self.floor=float(parameters["floor"])
            if self.rear.shape!=(769,) or not np.isfinite(self.rear).all() or not .5<=self.floor<=1:
                raise ValueError("invalid backplate weights")
        self.encoder=Encoder(backbone, device)

    def predict(self, bgr, hits):
        vectors=self.encoder.encode([crop(bgr,h["box"]) for h in hits])
        if self.rear is not None:
            scores=vectors@self.rear[:-1]+self.rear[-1]
            if not np.isfinite(scores).all():
                raise ValueError("invalid backplate score")
            for h,value in zip(hits,scores):
                x,y,r,b=h["box"]
                region=bgr[y:b,x:r]
                # Gray road panels need support from a learned post/rail appearance.
                # A saturated sign face must not be redirected solely by its outline.
                neutral=float(np.mean(np.ptp(region,axis=2)>48))<.16
                h.update(metal_score=float(value),metal_support=bool(neutral and value>=self.floor))
        return evidence(vectors,self.params)
