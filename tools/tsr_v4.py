"""One policy for sign-only rescans, proposal verification and edge adjustment."""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

if __package__:
    from . import tsr_v4_faces as faces, tsr_v4_edges as edges, tsr_v4_detail as detail
    from .tsr_country import checked, digest
    from .tsr_mining import SignMiner, candidates, CLASSES
else:
    import tsr_v4_faces as faces, tsr_v4_edges as edges, tsr_v4_detail as detail
    from tsr_country import checked, digest
    from tsr_mining import SignMiner, candidates, CLASSES

VERSION="tsr-global-4.0-rc1"
COMPONENTS=dict(face=faces.VERSION,detail=detail.VERSION,edge=edges.VERSION)
PARENT="255ee489c93c61fdd3f98a3b808873835e41320f2c0360b1fd4076908aeba746"


def validate(policy):
    if policy.get("version")!=VERSION or policy.get("components")!=COMPONENTS or policy.get("parent")!=PARENT:
        raise ValueError("TSR V4 version mismatch")
    for k in ("primary_margin","detail_margin","detail_threshold"):
        x=policy.get(k)
        if type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1:
            raise ValueError("invalid V4 threshold")
    if policy["detail_threshold"]<.35 or policy["detail_margin"]<policy["primary_margin"]:
        raise ValueError("invalid V4 detail policy")


def select(records, policy):
    kept=[]
    for h in records:
        small=h.get("detail",False)
        if small and h["score"]<policy["detail_threshold"]:
            continue
        if h["face_margin"]<policy["detail_margin" if small else "primary_margin"]:
            continue
        if h["face_kind"]!="front":
            continue
        kept.append(h)
    return kept


class Signs:
    def __init__(self,model,verifier,refiner,policy):
        validate(policy)
        if model.names!=dict(enumerate(CLASSES)):
            raise ValueError("V4 detector taxonomy")
        self.model=model
        self.verifier=verifier
        self.refiner=refiner
        self.policy=policy

    @classmethod
    def from_release(cls,release,model,device="cpu"):
        config=release.data["v4"]
        policy=json.loads(checked(release.root,config["policy"]).read_bytes())
        validate(policy)
        if release.data["detectors"]["v4"]["sha256"]!=PARENT:
            raise ValueError("wrong V4 detector")
        backbone=Path(release.data["backbones"][1])
        if set(policy["encoder"])!={"config.json","model.safetensors"}:
            raise ValueError("missing V4 backbone identity")
        for filename,sha in policy["encoder"].items():
            if digest(backbone/filename)!=sha:
                raise ValueError("V4 encoder drift")
        if device!="cpu" and not release.evaluation:
            raise ValueError("GPU face embedding is reserved for isolated evaluations")
        verifier=faces.FaceVerifier(checked(release.root,config["face"]),backbone,device)
        refiner=edges.EdgeRefiner(checked(release.root,config["edge"]))
        return cls(model,verifier,refiner,policy)

    def collect(self,image,cut=.35):
        # Match the primary pipeline including BGR preprocessing, NMS, and native pixel units.
        bgr=np.asarray(image.convert("RGB"))[:,:,::-1].copy()
        def detect(tile):
            pred,=SignMiner.predict(self.model,[Image.fromarray(tile[:,:,::-1])],960,.25)
            return candidates(pred,.25)
        if not math.isfinite(cut) or not .25<=cut<=1:
            raise ValueError("invalid V4 score cutoff")
        primary=[h for h in detect(bgr) if h["score"]>=cut]
        extra=detail.supplement(bgr,primary,detect,max(cut,self.policy["detail_threshold"]))
        hits=primary+extra
        if not hits:
            return []
        logits=self.verifier.predict(bgr,hits)
        refined=self.refiner.refine(bgr,[h["box"] for h in hits])
        if len(refined)!=len(hits) or logits.shape!=(len(hits),4) or not np.isfinite(logits).all():
            raise ValueError("incomplete TSR V4 inference")
        for h,z,box in zip(hits,logits,refined):
            x,y,r,b=box
            if not (0<=x<r<=image.width and 0<=y<b<=image.height):
                raise ValueError("refiner out of bounds")
            h.update(face_kind=faces.KINDS[int(z.argmax())],face_margin=float(z[0]-z[1:].max()),
                     detector_box=h["box"],edge_adjusted=h["box"]!=box,box=box,
                     source="detectors/v4.pt",model_sha256=PARENT,
                     sign_policy=VERSION)
        return hits

    def match(self,images,cut=.35):
        return [select(self.collect(im,cut),self.policy) for im in images]
