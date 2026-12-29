"""Independent post-render guards, deterministic track selection and asset caps."""
import math
from collections import Counter
from pathlib import Path
import cv2
import numpy as np

from tsr_p0_engine import checked_image
from tsr_p0_scan import read, digest, atomic


def normalized(roi):
    gray=cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(cv2.resize(gray,(88,88),interpolation=cv2.INTER_CUBIC),(5,5),1.1)


def similarity(source, result):
    """Compare the sign interior over small scale and translation offsets; exclude outer rim."""
    before=normalized(source)
    after=normalized(result)
    crop=after[21:67,17:71]
    if min(before.std(),crop.std())<8:
        return None
    high=-1.
    for factor in (.86,.93,1.,1.08,1.16):
        size=round(factor*88)
        b=cv2.resize(before,(size,size),interpolation=cv2.INTER_LINEAR)
        h,w=crop.shape
        margin=7
        yy,xx=(size-h)//2,(size-w)//2
        m=b[max(0,yy-margin):yy+h+margin,max(0,xx-margin):xx+w+margin]
        score=cv2.matchTemplate(m,crop,cv2.TM_CCOEFF_NORMED)
        high=max(high,float(score.max()))
    return high


def content(record):
    im=checked_image(record["frame"])
    raw=Path(record["image"]).read_bytes()
    if digest(raw)!=record["image_sha256"]:
        raise ValueError("winning image changed")
    out=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
    if out.shape!=im.shape:
        raise ValueError("winning dimensions changed")
    risks=[]
    measures=[]
    for obj in record["objects"]:
        x,y,r,b=obj["bbox"]
        a,c,d,e=obj["source_bbox"]
        value=similarity(im[c:e,a:d],out[y:b,x:r])
        v=obj["visual_check"]
        if not v["accepted"] or v["reasons"]:
            raise ValueError("inconsistent pixel evidence")
        m=v["metrics"]
        if value is None or value>=.80:
            risks.append("similar_content" if value is not None else "weak_texture")
        if m["correlation"]<.35 or m.get("missing_edges",0.)>.54:
            risks.append("weak_artwork")
        # An area whose entire face has a very weak change is not a useful substitution.
        if m["change_p95"]<15:
            risks.append("weak_change")
        measures.append(dict(target_id=obj["target_id"],similarity=value,correlation=m["correlation"],
                             texture=m.get("missing_edges",0.)))
    return dict(reasons=sorted(set(risks)),metrics=measures)


def choose(winners,tracks,checks,cap=50,quota=None):
    """One frame per content ID, at most one accepted edit per inferred track, never split a JPEG."""
    if type(cap) is not int or cap<=0:
        raise ValueError("invalid per-material budget")
    if quota is not None and (not isinstance(quota,dict) or any(type(v) is not int or v<0 for v in quota.values())):
        raise ValueError("invalid requested counts")
    decisions={}
    order=[]
    for fid,rec in winners.items():
        if checks[fid]["reasons"]:
            decisions[fid]=checks[fid]["reasons"][0]
            continue
        objs=rec["objects"]
        info=[tracks.get(o["target_id"]) for o in objs]
        if not info or not all(info):
            decisions[fid]="reserved"
            continue
        def quality(t,o):
            return (.42*t["quality"]+.28*max(0.,o["visual_check"]["metrics"]["correlation"])
                    +.16*o["rc10m_check"]["confidence"]+.14*o["rc10m_check"]["iou"])
        q=min(quality(t,o) for t,o in zip(info,objs))
        order.append((min(t["rank"] for t in info),-q,fid))
    seen=set()
    labels=Counter()
    selected=[]
    for _,_,fid in sorted(order):
        objects=winners[fid]["objects"]
        ids=[tracks[o["target_id"]]["track_id"] for o in objects]
        used=Counter(o["material"] for o in objects)
        if len(ids)!=len(set(ids)) or seen.intersection(ids):
            decisions[fid]="track_duplicate"
        elif any(labels[m]+n>(cap if quota is None else min(cap,quota.get(m,0))) for m,n in used.items()):
            decisions[fid]="material_cap"
        else:
            decisions[fid]="selected"
            selected.append(fid)
            seen.update(ids)
            labels.update(used)
    if len(selected)!=len(set(selected)) or sum(labels.values())!=len(seen):
        raise ValueError("unreconciled output")
    return selected,decisions,dict(labels)


def inspect_all(winners,tracks,directory,workers=3):
    from concurrent.futures import ThreadPoolExecutor
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    directory.mkdir(parents=True,exist_ok=True)
    version=digest(Path(__file__).read_bytes())
    def inspect(fid):
        row=winners[fid]
        if not all(o["target_id"] in tracks for o in row["objects"]):
            return {"reasons":["reserved"],"metrics":[]}
        path=directory/(fid+".json")
        tag=digest((version+row["image_sha256"]).encode())
        if path.exists():
            cached=read(path)
            if cached["tag"]==tag:
                return cached["result"]
        result=content(row)
        atomic(path,dict(tag=tag,result=result))
        return result
    ids=sorted(winners)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(zip(ids,pool.map(inspect,ids)))


if __name__=="__main__":
    from contextlib import closing
    from tsr_p1_batch import ROOT,ID,Queue
    with closing(Queue(ROOT/"queue.db")) as q:
        winners={r["frame_id"]:r["record"] for r in q.results(ID) if r["status"]=="passed"}
    tracks=read("tracks.json")
    checks=inspect_all(winners,tracks,ROOT/"content")
    print("measured",len(checks))
    ids,decisions,material=choose(winners,tracks,checks)
    print(Counter(decisions.values()),len(material),max(material.values(),default=0))
