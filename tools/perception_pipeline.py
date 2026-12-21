"""Shared release and model identities for perception consumers."""
import os

RELEASE = "perception-2026.12.21-v5.0"
OBJECT_MODEL = "/opt/ad_mining/yolov8x.pt"
SIGN_MODEL = "/opt/ad_mining/tsr_sign.pt"
SIGN_FALLBACK = "/opt/ad_mining/traffic-signs.pt"


def model_identity(path):
    try:
        stat = os.stat(path)
        return [str(path), stat.st_size, stat.st_mtime_ns]
    except OSError:
        return [str(path), None, None]


def release_record(stage, *models):
    return dict(release=RELEASE, stage=stage, models=[model_identity(path) for path in models if path])


def border_person(box, score, width, height):
    x1, y1, x2, y2 = box
    return bool(score < .75 and width and height and y1 >= .68 and y2 >= .97
                and (x1 <= .02 or x2 >= .98) and (x2-x1)*width >= 1.35*(y2-y1)*height)


def fuse_speed_scales(primary, detail, overlap):
    """Native resolution is authoritative except for weak, unsupported speed hits."""
    high=[d for d in detail if d["label"]=="speed_limit" and valid_detection(d)]
    result=[d for d in primary if d["label"]!="speed_limit" or d["score"]>=.35 or
            any(overlap(d["box"],h["box"])>=.4 for h in high)]
    for d in high:
        if d["score"]>=.6 and all(overlap(d["box"],p["box"])<.4 for p in result if p["label"]=="speed_limit"):
            result.append(dict(d,scale_support="1280"))
    return result


def valid_detection(d):
    import math
    try:
        x,y,r,b=d["box"]
        return (bool(d.get("label")) and not d.get("visual_rejection") and 0<=x<r<=1 and 0<=y<b<=1
                and 0<=d["score"]<=1 and all(math.isfinite(v) for v in (x,y,r,b)))
    except (ValueError,KeyError,TypeError):
        return False


def resolve_overlaps(detections, overlap, exclusive=False):
    """Keep actual observed geometry. Do not count a duplicate as new evidence."""
    result=[]
    for det in sorted(filter(valid_detection,detections),key=lambda d:-d["score"]):
        match=next((prev for prev in result if (exclusive or prev["label"]==det["label"])
                    and overlap(prev["box"],det["box"])>=.78),None)
        if match is None:
            result.append(dict(det))
        elif det["label"]!=match["label"]:
            match.setdefault("alternatives",[]).append(dict(label=det["label"],score=det["score"]))
            if match["score"]-det["score"]<.08:
                match["ambiguous"]=True
    return result


def representatives(tracks):
    """Select one observed box per track and apparent size band; never interpolate."""
    out=[]
    for tid,track in enumerate(tracks):
        if len({d["frame"] for d in track})<3:
            continue
        best={}
        for det in track:
            x,y,r,b=det["box"]
            if min(x,y,1-r,1-b)<.002 or det.get("ambiguous"):
                continue
            h=b-y
            band="small" if h<.035 else "medium" if h<.10 else "large"
            if band not in best or best[band]["score"]<det["score"]:
                best[band]=det
        for band,d in best.items():
            out.append(dict(track=tid,band=band,frame=d["frame"],label=d["label"],box=d["box"],score=d["score"]))
    return out
