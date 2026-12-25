"""Opt-in, versioned second pass for cone, bollard and speed-bump mining."""
import hashlib
import json
import math
import os
from functools import lru_cache
from pathlib import Path

import numpy as np

VERSION = "road-feedback-1.0-rc3"
CONE, POST, BUMP = LABELS = ("锥桶", "路桩", "减速带")
FEATURES = "siglip-so400m-384-full-frame-l2"
DELINEATOR = "thin flexible lane delineator post"


def enabled():
    return bool(os.getenv("UE5_ROAD_FEEDBACK"))


@lru_cache(maxsize=2)
def load(path, digest):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("road feedback digest changed")
    model = json.loads(raw)
    if model["version"] != VERSION or model["features"] != FEATURES or set(model["heads"]) != set(LABELS):
        raise ValueError("incompatible road feedback model")
    for h in model["heads"].values():
        if len(h["weights"]) != 1152 or not np.isfinite(h["weights"]+[h["cut"]]).all():
            raise ValueError("invalid feedback weights")
    return model


def configured():
    import perception_pipeline as core
    if not enabled():
        return None
    if os.getenv("PERCEPTION_CHANNEL")!="candidate":
        raise ValueError("road feedback RC is restricted to isolated candidates")
    path = core.checked_path("road_feedback")
    model=load(path,core.manifest()["specialists"]["road_feedback"]["sha256"])
    import bump_classifier as bc
    head=model.get("region",{})
    if (head.get("features")!=bc.FEATURES or head.get("version")!=bc.VERSION or
            len(head.get("weights",[]))!=2304 or not np.isfinite(head["threshold"])):
        raise ValueError("missing hard-negative classifier or incompatible features")
    return model


def positive(model, vector, label):
    h=model["heads"][label]
    return float(np.asarray(vector,dtype=float) @ h["weights"]) >= h["cut"]


def overlaps(a,b):
    x,y,u,v=a
    l,t,r,d=b
    inter=max(0,min(u,r)-max(l,x))*max(0,min(v,d)-max(t,y))
    small=min((u-x)*(v-y),(r-l)*(d-t))
    return small>0 and inter>=0.65*small


def proposals(detector, names, im, existing, wanted, confidence, device, quantize):
    """Rescan both road edges. Merge views before budgeting semantic crops."""
    import cv2
    w,h=im.size
    regions=[(0,0,w,h),(0,int(.30*h),math.ceil(.55*w),int(.82*h)),
             (int(.45*w),int(.30*h),w,int(.82*h))]
    candidates=[]
    for l,t,r,b in regions:
        crop=cv2.cvtColor(np.asarray(im.crop((l,t,r,b))),cv2.COLOR_RGB2BGR)
        kwargs={"quantize":quantize} if quantize else {}
        result=detector.predict([crop],imgsz=1280,conf=confidence,device=device,verbose=False,**kwargs)
        if len(result)!=1:
            raise ValueError("incomplete dense road detection")
        for x,y,u,v,score,k in result[0].boxes.data.cpu().tolist():
            label=names[int(k)]
            if label not in wanted or score<confidence or not np.isfinite([x,y,u,v,score]).all():
                continue
            if (l and x<=1) or (r<w and u>=r-l-1):
                continue
            box=[max(0,round(x+l)),max(0,round(y+t)),min(w,round(u+l)),min(h,round(v+t))]
            bw,bh=box[2]-box[0],box[3]-box[1]
            if bw<8 or bh<20 or bh<1.15*bw:
                continue
            candidates.append((float(score),label,box))
    occupied=[hit["box"] for hit in existing if hit["label"] in (CONE,POST)]
    extra=[]
    for score,label,box in sorted(candidates,reverse=True):
        if any(overlaps(box,b) for b in occupied):
            continue
        occupied.append(box)
        extra.append((label,box,score))
    return extra


def supplement(matcher, image, row, model, vector):
    from frame_road_objects import pad
    from perception_schedule import encode
    wanted=set(matcher.cfg["labels"]) & {CONE,POST}
    if not wanted:
        return []
    quantize=16 if matcher.device=="cuda" or matcher.cfg.get("inference_service") else None
    extra=proposals(matcher.detector,matcher.names,image,row,wanted,matcher.cfg["confidence"],
                    matcher.device,quantize)
    scores=[]
    # Separate crop batches bound peak memory without discarding crowded scenes.
    for offset in range(0,len(extra),6):
        batch=extra[offset:offset+6]
        crops=[image.crop(pad(image,box,.15)) for _,box,_ in batch]
        z=(encode(matcher,crops) @ matcher.text.T).detach().cpu().numpy()
        scores.extend(z)
    return verify_extra(extra,scores,matcher.names,matcher.delineator_index,model,vector)


def post_series(batch, scores, post_index, delineator):
    """Look for several independent slender post proposals on one projected line."""
    support=[]
    for i,((label,(x,y,u,v),_),z) in enumerate(zip(batch,scores)):
        if label!=POST or v-y<2.5*(u-x):
            continue
        if max(z[post_index],z[delineator])-max(np.delete(z,[post_index,delineator]))<.005:
            continue
        support.append(((x+u)/2,v,v-y,i))
    aligned=set()
    support.sort()
    # Consecutive triplets bound the cost even with many proposals.
    for a,b,c in zip(support,support[1:],support[2:]):
        if c[0]-a[0]<=0 or max(a[2],b[2],c[2])>2.5*min(a[2],b[2],c[2]):
            continue
        slope=(c[1]-a[1])/(c[0]-a[0])
        if abs(slope)<=.6 and abs(a[1]+slope*(b[0]-a[0])-b[1])<=.2*b[2]:
            aligned.update((a[3],b[3],c[3]))
    return aligned


def verify_extra(batch, scores, names, delineator, model, vector):
    if len(batch)!=len(scores):
        raise ValueError("incomplete semantic scores")
    hits=[]
    series=post_series(batch,scores,names.index(POST),delineator)
    for i,((label,box,score),values) in enumerate(zip(batch,scores)):
        accept=[names.index(label)]
        if label==POST and box[3]-box[1]>=2.5*(box[2]-box[0]):
            accept.append(delineator)
        values=np.asarray(values)
        margin=float(max(values[accept])-np.delete(values,accept).max())
        threshold=.005 if i in series or positive(model,vector,label) else .02
        if label==CONE and box[3]-box[1]>3*(box[2]-box[0]):
            threshold=max(threshold,.02)
        if not math.isfinite(margin) or margin<threshold:
            continue
        hits.append(dict(label=label,box=box,score=round(score,5),region=False,
                         priority=False,source=VERSION,semantic_margin=margin))
    return hits


class RepeatedRegion:
    """Require recurrence in the same recording AND similar local appearance."""
    def __init__(self):
        self.video=None
        self.regions={}

    def repeated(self, path, image, box):
        source,sep,tail=str(path).partition("/.ad-ref-v1/")
        parts=tail.split("/")
        if not sep or len(parts)<2 or not parts[1].isdigit():
            return False
        video=(source,parts[0])
        index=int(parts[1])
        if video!=self.video:
            self.video=video
            self.regions.clear()
        key=tuple(box)
        small=np.asarray(image.crop(box).convert("L").resize((24,12)),dtype=np.float32)
        previous=self.regions.get(key)
        count=1
        if previous is not None:
            last,anchor,n=previous
            if 0<index-last<=100 and np.abs(small-anchor).mean()<=14:
                small=anchor
                count=n+1
        if len(self.regions)>=64 and key not in self.regions:
            del self.regions[next(iter(self.regions))]
        self.regions[key]=(index,small,count)
        return count>=3


def retain_bump(hit, repeated, supports):
    # A negative full-frame vote alone cannot suppress small or worn bumps.
    if not repeated or supports or hit.get("reused_from"):
        return True
    if hit.get("scale")=="local-rubber":
        gaps=hit.get("road_gaps") or []
        return not (len(gaps)>=2 and min(gaps)<0 and hit.get("bump_margin",1)<.5)
    return True


def region_targets(hits):
    return [h for h in hits if h["label"]==BUMP and h.get("scale") in ("local-rubber","wide")
            and not h.get("reused_from") and not h.get("manual")]


def apply_regions(model, hits, features):
    import bump_classifier as bc
    targets=region_targets(hits)
    if len(features)!=len(targets):
        raise ValueError("region count mismatch")
    if not targets:
        return
    head=model["region"]
    margins=bc.predict(head,features)-head["threshold"]
    removed=set()
    for hit,value in zip(targets,margins):
        if value<0:
            removed.add(id(hit))
        else:
            hit.update(road_feedback=VERSION,region_margin=float(value))
    hits[:]=[h for h in hits if id(h) not in removed]


def refine(matcher, images, metadata, rows):
    if not enabled() or not images:
        return
    cfg=matcher.cfg
    if (cfg.get("mode")!="object" or cfg.get("target") or not cfg.get("expand")
            or not set(cfg["labels"]).intersection(LABELS)):
        return
    if len(images)!=len(rows) or len(rows)!=len(metadata):
        raise ValueError("road feedback batch mismatch")
    model=configured()
    if not hasattr(matcher,"road_history"):
        matcher.road_history=RepeatedRegion()
    small=set(cfg["labels"]) & {CONE,POST}
    for image,meta,row in zip(images,metadata,rows):
        if not small and not any(h["label"]==BUMP for h in row):
            continue
        vector=matcher.features([image])[0].detach().cpu().numpy()
        if vector.shape!=(1152,) or not np.isfinite(vector).all():
            raise ValueError("invalid frame embedding")
        if small:
            row.extend(supplement(matcher,image,row,model,vector))
        targets=region_targets(row)
        if targets:
            from bump_classifier import features
            apply_regions(model,row,features(matcher,[(image,h["box"]) for h in targets]))
        keep=[]
        for hit in row:
            if hit["label"]==BUMP and hit.get("scale")=="local-rubber":
                repeated=matcher.road_history.repeated(meta.get("path",""),image,hit["box"])
                if not retain_bump(hit,repeated,positive(model,vector,BUMP)):
                    continue
            keep.append(hit)
        row[:]=keep
