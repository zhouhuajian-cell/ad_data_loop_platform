"""One policy for sign-only rescans, proposal verification and edge adjustment."""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

if __package__:
    from . import tsr_v4_faces as faces, tsr_v4_edges as edges, tsr_v4_detail as detail
    from . import tsr_v4_triangle as triangle, tsr_rc3_classifier as real
    from .tsr_country import checked, digest
    from .tsr_mining import SignMiner, candidates, CLASSES
else:
    import tsr_v4_faces as faces, tsr_v4_edges as edges, tsr_v4_detail as detail
    import tsr_v4_triangle as triangle, tsr_rc3_classifier as real
    from tsr_country import checked, digest
    from tsr_mining import SignMiner, candidates, CLASSES

VERSION="tsr-global-4.0-rc3"
COMPONENTS=dict(rear=real.REAR_VERSION,face=real.VERSION,detail=detail.VERSION,edge=edges.VERSION,triangle=triangle.VERSION)
# Minimum top-vs-runner-up gap, not a calibrated probability.
NEGATIVE_GAPS={"ad":.40,"junk":.50,"rear":.25}
PARENT="255ee489c93c61fdd3f98a3b808873835e41320f2c0360b1fd4076908aeba746"


def validate(policy):
    if policy.get("version")!=VERSION or policy.get("components")!=COMPONENTS or policy.get("parent")!=PARENT:
        raise ValueError("TSR V4 version mismatch")
    if policy.get("negative_gaps")!=NEGATIVE_GAPS:
        raise ValueError("unversioned negative decision policy")
    for k in ("primary_margin","detail_margin","detail_threshold"):
        x=policy.get(k)
        if type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1:
            raise ValueError("invalid V4 threshold")
    if policy["detail_threshold"]<.35 or policy["detail_margin"]<policy["primary_margin"]:
        raise ValueError("invalid V4 detail policy")


def grade(hit,policy):
    """Split face verification from taxonomy confidence and human decisions."""
    kind=hit["face_kind"]
    margin=hit["face_margin"]
    lead=hit["class_gap"]
    if (kind not in faces.KINDS or not math.isfinite(margin) or not math.isfinite(lead)
            or lead<0 or (kind=="front" and margin<0) or (kind!="front" and margin>0)):
        raise ValueError("invalid TSR decision evidence")
    rear=hit.get("rear_margin")
    if rear is None or not math.isfinite(rear):
        raise ValueError("missing real-world rear evidence")
    if (kind=="rear" and rear<=0) or (kind!="rear" and rear>0):
        # Never suppress a front on the basis of a metal pattern alone.
        decision="review"
    elif kind=="front":
        cutoff=policy["detail_margin" if hit.get("detail") else "primary_margin"]
        decision="front" if margin>=cutoff else "review"
    elif lead<policy["negative_gaps"][kind]:
        decision="review"
    else:
        decision="back" if kind=="rear" else "reject"
    hit.update(decision=decision,priority=decision=="front",needs_review=decision=="review",
               simulation_only=decision=="back")
    if decision=="back":
        hit.update(fine_code="Other",fine_id=0,label="Other",needs_review=True)
    return hit


def select(records, policy, *, include_review=True):
    """Return front predictions and optionally review candidates, never simulation backs."""
    result=[]
    for h in records:
        if h.get("sign_policy")!=VERSION or h.get("decision") not in ("front","review","back","reject"):
            raise ValueError("ungraded or stale TSR hit")
        if h.get("detail") and h["score"]<policy["detail_threshold"]:
            continue
        if h["decision"]=="front" or (include_review and h["decision"]=="review"):
            if h.get("simulation_only"):
                raise ValueError("simulation-only sign in front route")
            result.append(h)
    return sorted(result,key=lambda h:(h["decision"]!="front",-h["score"]))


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
        context=Path(release.data["backbones"][0])
        if not policy.get("context") or set(policy["context"])!={"config.json","model.safetensors","preprocessor_config.json"}:
            raise ValueError("missing context weights")
        if any(release.data["backbone_hashes"].get(str(context/name))!=pin
               for name,pin in policy["context"].items()):
            raise ValueError("context identity mismatch")
        verifier=real.ContextVerifier(checked(release.root,config["face"]),backbone,device,
                                    rear=checked(release.root,config["rear"]))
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
            proposed=box
            box=triangle.protect(bgr,h,proposed)
            x,y,r,b=box
            if not (0<=x<r<=image.width and 0<=y<b<=image.height):
                raise ValueError("refiner out of bounds")
            ordered=np.sort(z)
            h.update(class_gap=float(ordered[-1]-ordered[-2]),triangle_protected=proposed!=box,
                     face_kind=faces.KINDS[int(z.argmax())],face_margin=float(z[0]-z[1:].max()),
                     detector_box=h["box"],edge_adjusted=h["box"]!=box,box=box,
                     source="detectors/v4.pt",model_sha256=PARENT,
                     sign_policy=VERSION)
            grade(h,self.policy)
        return hits

    def match(self,images,cut=.35,*,audit=None):
        results=[]
        for image in images:
            raw=self.collect(image,cut)
            if audit is not None:
                audit.append(raw)
            results.append(select(raw,self.policy))
        return results
