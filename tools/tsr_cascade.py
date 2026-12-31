"""Versioned sign detection cascade. Never propagate an old detection into a new frame."""
from collections import Counter
import math
import numpy as np
if __package__:
    from .tsr_mining import candidates, iou
else:
    from tsr_mining import candidates, iou

RC6="tsr-cascade-4.0-rc6"
RC7="tsr-distilled-4.0-rc7"
POLICY=dict(primary=.35,weak=.14,strong=.70,unpaired=.60,overlap=.35,max_gap=.25,refresh=.5)


def merge(fast,large):
    # Never let an overlapping supplementary box evict a primary hit.
    out=[dict(h,branch="primary") for h in fast if h["score"]>=POLICY["primary"]]
    for h in large:
        if any(iou(h["box"],x["box"])>=POLICY["overlap"] for x in out):
            continue
        agreement=any(iou(h["box"],x["box"])>=POLICY["overlap"] for x in fast)
        if h["score"]>=POLICY["unpaired"] or (agreement and h["score"]>=POLICY["primary"]):
            out.append(dict(h,branch="supplement",corroborated=agreement))
    return out


def thumbnail(frame):
    import cv2
    return cv2.resize(cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY),(320,180),interpolation=cv2.INTER_AREA)


def tracks(previous,current,old,now,shape):
    """One-to-one match of current detections to flow-verified prior locations."""
    import cv2
    if not old or len(now)!=len(old) or np.mean(cv2.absdiff(previous,current))>22:
        return False
    sy,sx=180/shape[0],320/shape[1]
    centers=np.array([[(x+r)*sx/2,(y+b)*sy/2] for x,y,r,b in (h["box"] for h in old)],np.float32)
    pts,ok,_=cv2.calcOpticalFlowPyrLK(previous,current,centers,None,winSize=(15,15),maxLevel=2)
    if pts is None or not ok.all() or not np.isfinite(pts).all():
        return False
    back,ok,_=cv2.calcOpticalFlowPyrLK(current,previous,pts,None,winSize=(15,15),maxLevel=2)
    if back is None or not ok.all() or not np.isfinite(back).all() or np.max(np.linalg.norm(back-centers,axis=1))>1.5:
        return False
    pool=list(now)
    for h,(dx,dy) in zip(old,pts-centers):
        x,y,r,b=h["box"]
        moved=[x+dx/sx,y+dy/sy,r+dx/sx,b+dy/sy]
        best=max(range(len(pool)),key=lambda i:iou(pool[i]["box"],moved))
        match=pool.pop(best)
        if match["tsr_class"]!=h["tsr_class"] or iou(match["box"],moved)<.52:
            return False
    return True


class Cascade:
    def __init__(self,small,teacher,version,identity):
        if version not in (RC6,RC7) or not identity or small is teacher:
            raise ValueError("distinct, pinned detectors required")
        self.small,self.teacher=small,teacher
        self.version,self.identity=version,identity
        self.counts=Counter()
        self.previous=None

    def detect(self,frame,*,source=None,seconds=None,temporal=True):
        if frame.dtype!=np.uint8 or frame.ndim!=3 or frame.shape[2]!=3:
            raise ValueError("expected BGR uint8")
        seq=bool(temporal and source and seconds is not None and math.isfinite(seconds))
        last,self.previous=self.previous,None
        self.counts["frames"]+=1
        fast=candidates(self.small(frame),POLICY["weak"])
        strong=[h for h in fast if h["score"]>=POLICY["primary"]]
        gray=thumbnail(frame) if seq else None
        stable=bool(seq and last and last[0]==source and last[1]==frame.shape
                    and 0<seconds-last[2]<=POLICY["max_gap"]
                    and seconds-last[3]<POLICY["refresh"]
                    and tracks(last[4],gray,last[5],strong,frame.shape))
        uncertain=not strong or any(h["score"]<POLICY["strong"] or
                min(h["box"][2]-h["box"][0],h["box"][3]-h["box"][1])<.015*max(frame.shape[:2])
                for h in fast)
        # If the last teacher discovered an extra sign, the whole scene needs rechecking.
        reuse=stable and bool(strong) and len(fast)==len(strong) and min(h["score"] for h in strong)>=.50
        need=(uncertain or seq) and not reuse
        large=[]
        if need:
            self.counts["teacher"]+=1
            large=candidates(self.teacher(frame),POLICY["primary"])
        elif reuse:
            self.counts["reused"]+=1
        out=merge(fast,large)
        if seq:
            self.previous=(source,frame.shape,seconds,seconds if need else last[3],gray,out)
        for hit in out:
            hit.update(sign_policy=self.version,model_bundle=self.identity,validation_only=True,
                       source=self.identity+"/"+hit["branch"],needs_review=True,priority=False)
        return out
