"""Shared open-vocabulary escalation. Job results and review state never enter the Hub cache."""
from collections import Counter
import hashlib
import math
import os
from pathlib import Path
import numpy as np

if __package__:
    from . import tsr_cascade as temporal, perception_fastpath as fastpath, fusion_calibration as calibration
    from .tsr_mining import iou
else:
    import tsr_cascade as temporal, perception_fastpath as fastpath, fusion_calibration as calibration
    from tsr_mining import iou

VERSION="multiscene-fusion-1.0-rc2"
# One ordered prompt group for commonly co-mined classes across all clients.
ROAD={"traffic cone":"traffic cone","bollard":"traffic bollard",
      "water filled road barrier":"plastic water filled traffic barrier",
      "construction barricade":"construction barricade"}
ALIASES={"锥桶":"traffic cone","锥筒":"traffic cone","路桩":"bollard","traffic bollard":"bollard",
         "水马":"water filled road barrier","施工围挡":"construction barricade","防撞桶":"traffic crash barrel",
         "道路落物":"road debris","轮胎":"discarded tire on road","三角警示牌":"warning triangle on road",
         "货车":"truck","大货车":"truck","卡车":"truck","行人":"person","摩托车":"motorcycle",
         "自行车":"bicycle","叉车":"forklift","小车":"car","公交车":"bus"}
PROTECTED={"speed_bump","speed bump","road speed bump","减速带","减速丘","减速坎",
           "traffic sign","道路交通标识牌","交通标牌","tsr","road fork","车道线分叉","车道线"}
GROUND_CUT=.25
FAST_OPTIONS={"imgsz":640,"conf":.25}


def fast_operator(image,labels,rpc,weight):
    # Only the Hub owns the model. FrameCache sees the exact same BGR array and options.
    bgr=np.asarray(image.convert("RGB"))[:,:,::-1].copy()
    extra={"fusion_bundle":fastpath.pin()} if fastpath.pin() else {}
    info,boxes=rpc.call("detect",[bgr],weight=weight,prompts=list(labels.values()),options=dict(FAST_OPTIONS),**extra)
    if info.get("names")!=list(labels.values()) or len(boxes)!=1:
        raise ValueError("unexpected small detector vocabulary or batch")
    rpc.validate_boxes(info["names"],boxes,[bgr])
    keys=list(labels)
    return [dict(label=keys[int(i)],score=float(s),box=[round(x),round(y),round(r),round(b)],
                 source="world-small") for x,y,r,b,s,i in boxes[0].tolist() if min(r-x,b-y)>=7]



def canonical(key):
    s=" ".join(str(key).strip().lower().split())
    return ALIASES.get(s,s)


def contract():
    mode=os.getenv("PERCEPTION_FUSION_MODE","off")
    if mode=="off":
        return None
    if mode!="shadow":
        raise ValueError("未验收的融合策略仅允许影子运行")
    hub=os.getenv("SCENE_HUB_SHA256","")
    if len(hub)!=64 or any(c not in "0123456789abcdef" for c in hub):
        raise RuntimeError("融合任务必须绑定统一感知服务")
    files=(Path(__file__),Path(calibration.__file__),Path(temporal.__file__),Path(fastpath.__file__),Path(__file__).with_name("fusion_clients.py"))
    return dict(version=VERSION,mode=mode,hub=hub,fast=fastpath.pin(),calibration=calibration.identity(),
                code=hashlib.sha256(b"".join(p.read_bytes().replace(b"\r\n",b"\n") for p in files)).hexdigest())


def validate(pin):
    if pin!=contract():
        raise ValueError("通用融合版本或调度配置已变化，禁止混用")


def batches(labels):
    keys=sorted({canonical(k) for k in labels}-PROTECTED-{""})
    if set(keys)&set(ROAD):
        yield dict(ROAD)
    for name in keys:
        if name not in ROAD:
            yield {name:name}


def good(hit,w,h):
    l,t,r,b=hit["box"]
    if not (0<=l<r<=w and 0<=t<b<=h and 0<=hit["score"]<=1):
        raise ValueError("invalid detector evidence")
    return (hit["score"]>=.70 and min(r-l,b-t)>=max(12,.015*max(w,h))
            and not any(hit.get(k) for k in ("expanded","needs_review","weak_context","region")))


def eligible(hit,confidence):
    evidence=hit.get("verification")
    if evidence is not None:
        # Use the learned class operating point instead of a universal proposal floor.
        # The task confidence and reference similarity remain hard lower bounds.
        return evidence["state"]=="support" and hit["score"]>=max(GROUND_CUT,confidence)
    return hit["score"]>=max(.40 if hit.get("corroborated") else .55,confidence)


def choose(primary,extra,labels,confidence,similarity=None):
    """Do not let auxiliary evidence evict base matches or become a training label."""
    result=[]
    if not 0<=confidence<=1:
        raise ValueError("invalid confidence")
    for h in sorted(extra,key=lambda v:-v["score"]):
        name=h["label"]
        if name not in labels or name in PROTECTED:
            continue
        if any(p["label"]==name and iou(h["box"],p["box"])>=.35 for p in primary+result):
            continue
        if not eligible(h,confidence):
            continue
        if similarity is not None:
            value=h.get("similarity")
            if value is None or not math.isfinite(value) or value<similarity:
                continue
        result.append(dict(h,priority=False,needs_review=True,decision="review",expanded=True,
                           training_eligible=False,validation_only=True,fusion_version=VERSION))
    return result


class Fusion:
    """One instance per job or Clip, with canonical Hub primitives and per-source motion state."""
    def __init__(self,predict,fast_detector=None,verifier=None):
        self.verifier=verifier
        self.conflicts=[]
        self.predict=predict
        self.fast_detector=fast_detector
        self.counts=Counter()
        self.previous=None

    def review(self,image,labels,primary,*,source=None,seconds=None,confidence=.35,
               similarity=None,visual=None):
        names=sorted({canonical(k) for k in labels}-PROTECTED-{""})
        last,self.previous=self.previous,None
        self.conflicts=[]
        if not names:
            return []
        w,h=image.size
        fast=[dict(p,label=canonical(p["label"])) for p in primary if canonical(p["label"]) in names]
        self.counts["frames"]+=1
        clear={p["label"] for p in fast if good(p,w,h)}
        missing=set(names)-clear
        seq=bool(source and seconds is not None and math.isfinite(seconds))
        stamp=(source,tuple(names),image.size)
        rgb=np.asarray(image.convert("RGB")) if seq else None
        gray=temporal.thumbnail(rgb[:,:,::-1]) if seq else None
        current=[dict(p,tsr_class=p["label"]) for p in fast]
        stable=bool(seq and last and current and stamp==last[0] and 0<seconds-last[1]<=.25
                    and seconds-last[2]<.5 and all(p["score"]>=.50 and not p.get("needs_review") for p in fast)
                    and {p["label"] for p in fast}==set(names)
                    and temporal.tracks(last[3],gray,last[4],current,rgb.shape))
        descriptor=None
        def assess(proposals):
            nonlocal descriptor
            if self.verifier is not None and proposals:
                if descriptor is None and any(h["label"] in self.verifier.models for h in proposals):
                    descriptor=self.verifier.extract(image)
                decisions=self.verifier.classify(image,proposals,descriptor)
                if len(decisions)!=len(proposals):
                    raise ValueError("incomplete verification")
                for d,hit in zip(decisions,proposals):
                    if d is not None:
                        hit["verification"]=d
                        self.counts["verified_regions"]+=1
        assess(fast)
        self.conflicts=[h for h in fast if h.get("verification",{}).get("state")=="conflict"]
        if self.conflicts:
            self.counts["disputed_primary"]+=len(self.conflicts)
            missing.update(p["label"] for p in self.conflicts)
            stable=False
        if stable:
            self.counts["temporal_reuse"]+=1
            self.previous=(stamp,seconds,last[2],gray,current)
            return []
        if seq:
            missing=set(names)
        if not missing:
            self.counts["strong_primary"]+=1
            return []
        extra=[]
        for prompts in batches(missing):
            # The shared Hub hashes RGB bytes, ordered prompts, threshold, weights and runtime.
            lightweight=self.fast_detector(image,prompts) if self.fast_detector else []
            if self.fast_detector:
                self.counts["small_calls"]+=1
            for hit in lightweight:
                if hit["label"] not in prompts:
                    raise ValueError("unexpected small detector class")
                good(hit,w,h)
            strong={p["label"] for p in lightweight if good(p,w,h) and p["score"]>=max(.80,confidence)}
            direct=[p for p in lightweight if p["label"] in strong and p["score"]>=max(.80,confidence)]
            # A reference has to match an actual crop. Do not skip the heavy path on class alone.
            if (missing & set(prompts))<=strong and similarity is None:
                rows=direct
            else:
                rows=list(self.predict(image,prompts))
                self.counts["ground_calls"]+=1
                for candidate in rows:
                    good(candidate,w,h)
                for p in lightweight:
                    if p["score"]<.35:
                        continue
                    if any(d["label"]==p["label"] and iou(p["box"],d["box"])>=.5 for d in rows):
                        self.counts["corroborated"]+=1
                        for j,d in enumerate(rows):
                            if d["label"]==p["label"] and iou(p["box"],d["box"])>=.5:
                                rows[j]=dict(d,corroborated=True,small_score=float(p["score"]))
                rows.extend(direct)
            for hit in rows:
                if hit["label"] not in prompts:
                    raise ValueError("unexpected open-vocabulary label")
                good(hit,w,h)
                if hit["label"] in missing:
                    extra.append(dict(hit))
        assess(extra)
        if similarity is not None:
            if visual is None or not 0<=similarity<=1:
                raise ValueError("missing reference verifier")
            # Eligibility only. Resolve duplicate reference proposals *after* scoring,
            # since a lower detector score can still match the image more closely.
            extra=[p for p in extra if eligible(p,confidence)]
            if extra:
                matches=visual(image,[p["box"] for p in extra])
                if len(matches)!=len(extra):
                    raise ValueError("reference evidence incomplete")
                for row,value in zip(extra,matches):
                    row["similarity"]=float(value)
        added=choose(fast,extra,missing,confidence,similarity)
        if seq and not added and not self.conflicts:
            self.previous=(stamp,seconds,seconds,gray,current)
        self.counts["review_boxes"]+=len(added)
        return added
