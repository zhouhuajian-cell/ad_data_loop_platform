"""Conservative country additions. Preserve every original sign and its original score."""
from math import isfinite


def merge(primary, extra, floor, source, *, verification=False):
    if __package__:
        from .tsr_mining import iou
    else:
        from tsr_mining import iou
    if not isfinite(floor) or not .35<=floor<=1:
        raise ValueError("invalid calibrated floor")
    result=list(primary)
    for item in sorted(extra,key=lambda row:-row["score"]):
        if item["score"]<floor:
            continue
        overlaps=[x for x in result if iou(item["box"],x["box"])>=.35]
        if overlaps:
            # A known simulated panel has its own geometry. Preserve a second
            # localization for reclassification, never as a second mining hit.
            if not verification or not any(x.get("tsr_class")==item.get("tsr_class")
                    and not x.get("expanded") and item["score"]>x["score"] for x in overlaps):
                continue
            result.append(dict(item,source=source,priority=False,verification_only=True))
        else:
            result.append(dict(item,source=source,priority=False,added_by_country=True))
    return result


def compare(gt, old, extra, source, floor):
    if __package__:
        from .tsr_acceptance import score
    else:
        from tsr_acceptance import score
    if set(gt)!=set(old) or set(gt)!=set(extra):
        raise ValueError("incomplete replay")
    before=score([(labels,old[k]) for k,labels in gt.items()])
    after=score([(labels,merge(old[k],extra[k],floor,source)) for k,labels in gt.items()])
    drops=[]
    for field in ("frame","iou50","iou75","iou85"):
        for m in ("p","r"):
            a,b=before[field][m],after[field][m]
            if a is None or b is None or b<a:
                drops.append(field+"."+m)
    return {"before":before,"after":after,"drops":drops}


def calibrate(gt,old,extra,source):
    # Calibrate on a named development split only. 1.0 disables additions.
    tried=[]
    for floor in (.60,.65,.70,.75,.80,.85,.90,.95,1.):
        stats=compare(gt,old,extra,source,floor)
        if not stats["drops"]:
            tried.append((stats["after"]["iou50"]["tp"],floor))
    if not tried:
        raise ValueError("insufficient baseline")
    return max(tried)[1]

def policy(data,countries):
    if set(data)!=set(countries):
        raise ValueError("nine-country policy required")
    floors={}
    for cc,row in data.items():
        value=row["floor"]
        if (row["detector"]!=("v2" if cc=="CN" else "v1")
                or not isfinite(value) or not .35<=value<=1):
            raise ValueError("invalid route for "+cc)
        floors[cc]=value
    return floors
