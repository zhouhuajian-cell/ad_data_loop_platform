"""Per-country release gate and paired replay of archived, original image coordinates."""
import argparse
import json
import math
import os
from pathlib import Path
from statistics import mean,median

if __package__:
    from .tsr_country import COUNTRIES,digest
    from .tsr_mining import candidates,iou
else:
    from tsr_country import COUNTRIES,digest
    from tsr_mining import candidates,iou


def metric(tp,fp,fn):
    return dict(tp=tp,fp=fp,fn=fn,p=tp/(tp+fp) if tp+fp else None,
                r=tp/(tp+fn) if tp+fn else None)


def pairs(truth,hits,threshold):
    used=set()
    for h in sorted(hits,key=lambda row:-row["score"]):
        best=max(((iou(g["box"],h["box"]),j) for j,g in enumerate(truth) if j not in used),
                 default=(0,None))
        if best[0]>=threshold:
            used.add(best[1])
            yield truth[best[1]],h,best[0]


def score(rows):
    n=sum(len(g) for g,h in rows)
    predicted=sum(len(h) for g,h in rows)
    result={}
    for cut in (.50,.75,.85):
        matches=[m for g,h in rows for m in pairs(g,h,cut)]
        k=len(matches)
        result["iou%d"%round(cut*100)]=metric(k,predicted-k,n-k)
        if cut==.50:
            result["mean_iou_matched"]=mean([v for g,h,v in matches]) if k else None
            result["mean_iou_all"]=sum(v for g,h,v in matches)/n if n else None
            for axis,name in [(0,"width"),(1,"height")]:
                result[name+"_ratio"]=median([(h["box"][axis+2]-h["box"][axis])/
                    (g["box"][axis+2]-g["box"][axis]) for g,h,v in matches]) if k else None
            result["center_error_px"]=median([sum(((g["box"][i]+g["box"][i+2]-
                 h["box"][i]-h["box"][i+2])/2)**2 for i in (0,1))**.5 for g,h,v in matches]) if k else None
    result["frame"]=metric(sum(bool(g and h) for g,h in rows),
                           sum(bool(h and not g) for g,h in rows),sum(bool(g and not h) for g,h in rows))
    return result


def fine_score(rows):
    matched=[m for g,h in rows for m in pairs(g,h,.5)]
    high=[m for m in matched if m[1]["fine_score"]>=.70]
    def accuracy(items):
        return sum(g["code"]==h["fine_code"] for g,h,_ in items)/len(items) if items else None
    targets=sum(g["code"]!="Other" for gt,_ in rows for g in gt)
    predictions=sum(h["fine_code"]!="Other" for _,hits in rows for h in hits)
    tp=sum(g["code"]==h["fine_code"]!="Other" for g,h,_ in matched)
    return dict(matched=len(matched),top1=accuracy(matched),high_count=len(high),
                high_accuracy=accuracy(high),end_to_end=metric(tp,predictions-tp,targets-tp))


V4_REFERENCES=("active","v1","v2","v3","v3_rc2")
V4_LEVELS=("frame","iou50","iou75","iou85")
RC3_VERSION="tsr-global-4.0-rc3"
RC3_REFERENCES=(*V4_REFERENCES,"v4_rc1","v4_rc2","v4_rc21")


def _v4_metric(value):
    """Require nonempty, internally consistent confusion counts and exact rates."""
    if not isinstance(value,dict):
        return False
    counts=[value.get(k) for k in ("tp","fp","fn")]
    if not all(type(n) is int and n>=0 for n in counts):
        return False
    expected=metric(*counts)
    return all(expected[k] is not None and type(value.get(k)) in (float,int)
               and 0<=value[k]<=1 and math.isclose(value[k],expected[k],rel_tol=1e-12)
               for k in ("p","r"))


def _v4_blockers(row):
    bad=[]
    if row.get("independent") is not True:
        bad.append("source_isolation")
    if not all(type(row.get(k)) is int and row[k]>0 for k in ("positive","negative")):
        bad.append("missing_positive_or_negative")
    if row.get("verified_ad_rear_negatives") is not True:
        bad.append("ad_rear_truth")
    if "merged" in row or row.get("addition_floor") is not None:
        bad.append("policy")
    # The same frames and ground-truth boxes must be scored at all cutoffs.
    total_boxes=None
    valid={}
    references=V4_REFERENCES
    if row.get("version")==RC3_VERSION:
        references=RC3_REFERENCES
        auto=row.get("auto_front")
        candidate=row.get("v4")
        if (row.get("graded") is not True or row.get("scope")!="auto_front"
                or not isinstance(auto,dict) or not isinstance(candidate,dict)
                or any(not _v4_metric(auto.get(level)) or candidate.get(level)!=auto[level]
                       for level in V4_LEVELS)):
            bad.append("review_not_automatic")
        if row.get("hard_truth_verified") is not True:
            bad.append("hard_sample_truth")
    elif row.get("graded"):
        references=(*references,"v4_rc1")
        if row.get("scope")!="auto_front":
            bad.append("review_not_automatic")
    for name in ("v4",*references):
        results=row.get(name)
        predicted=None
        for level in V4_LEVELS:
            value=results.get(level) if isinstance(results,dict) else None
            if not _v4_metric(value):
                bad.append(name+"."+level+".invalid_metric")
                continue
            valid[name,level]=value
            truth=value["tp"]+value["fn"]
            if level=="frame":
                if (truth!=row.get("positive") or type(row.get("negative")) is not int
                        or value["fp"]>row["negative"]):
                    bad.append(name+".frame.support")
                continue
            if total_boxes is None:
                total_boxes=truth
            if predicted is None:
                predicted=value["tp"]+value["fp"]
            if truth!=total_boxes or value["tp"]+value["fp"]!=predicted:
                bad.append(name+"."+level+".support")
    if row.get("version")==RC3_VERSION:
        for level in ("iou50","frame"):
            values=valid.get(("v4",level))
            for axis in ("p","r"):
                if not values or values[axis]<=.90:
                    bad.append("below_target."+level+"."+axis)
    for ref in references:
        for level in V4_LEVELS:
            if (ref,level) in valid and ("v4",level) in valid:
                for k in ("p","r"):
                    if valid["v4",level][k]<valid[ref,level][k]:
                        bad.append(".".join((ref,level,k)))
    for name in ("fine_reference","frame_mining","clip_mining"):
        trial=row.get(name)
        if (not isinstance(trial,dict) or not all(_v4_metric(trial.get(t)) for t in ("before","after"))
                or any(trial["after"][k]<trial["before"][k] for k in ("p","r"))):
            bad.append(name)
    if row.get("unmapped_assets") or row.get("simulation_accepted") is not True:
        bad.append("simulation")
    return bad


def blockers(row):
    if row["route"]=="v4":
        return _v4_blockers(row)
    bad=[]
    if not row["independent"]:
        bad.append("source_isolation")
    if not row["negative"] or not row["positive"]:
        bad.append("missing_positive_or_negative")
    candidate=row.get("merged",row[row["route"]])
    references=("active","v1")
    if row["route"]=="v3":
        references+=("v2",)
        if not row.get("verified_ad_rear_negatives"):
            bad.append("ad_rear_truth")
    for ref in references:
        for field in ("frame","iou50","iou75","iou85"):
            for m in ("p","r"):
                before,after=row[ref][field][m],candidate[field][m]
                if before is None or after is None or after<before:
                    bad.append(".".join([ref,field,m]))
    # Require paired fine-grained and business-task evidence before changing production.
    for name in ("fine_reference","frame_mining","clip_mining"):
        trial=row.get(name)
        if not trial or any(trial["after"][k] is None or trial["before"][k] is None
                            or trial["after"][k]<trial["before"][k] for k in ("p","r")):
            bad.append(name)
    if row.get("unmapped_assets") or not row.get("simulation_accepted"):
        bad.append("simulation")
    return bad


def require_gate(release):
    if any(route.get("detector")=="v4" for route in release.data["routes"].values()):
        raise ValueError("V4 requires validated per-country rollout evidence")
    gate=release.root/"approval.json"
    if not os.getenv("TSR_COUNTRY_GATE_SHA256") or digest(gate)!=os.environ["TSR_COUNTRY_GATE_SHA256"]:
        raise ValueError("缺少标牌发布验收记录")
    data=json.loads(gate.read_bytes())
    if (data["release"]!=release.pin or set(data["countries"])!=set(COUNTRIES)
            or not data.get("gpu_passed") or not data.get("frozen_sha256")):
        raise ValueError("标牌验收版本不一致")
    for cc,row in data["countries"].items():
        cfg=release.data["routes"][cc]
        if (row["route"]!=cfg["detector"] or row.get("addition_floor")!=cfg.get("addition_floor")
                or (cfg.get("addition_floor") is not None and "merged" not in row) or blockers(row)):
            raise ValueError(cc+" 未通过标牌质量门禁")


def evaluate(root,manifest,fine_file="fine.json",training=None):
    import hashlib
    release=json.loads(manifest.read_bytes())
    if any(route.get("detector")=="v4" for route in release["routes"].values()):
        raise ValueError("V4 requires final SDK detections from the V4 evaluator, not raw detector outputs")
    from train_per_country_heads import map_xml_object_to_class
    from tsr_geometry import bounds
    pin=digest(manifest)
    result={}
    training_ids=set()
    training_groups=set()
    if training:
        for file in training:
            for item in json.loads(file.read_bytes()):
                training_ids.add(item["sha"])
                training_groups.add(item["group"])
    seen=set()
    freeze=hashlib.sha256()
    individual={}
    for cc in release["routes"]:
        path=root/cc
        rows,pred,classified=[json.loads((path/f).read_bytes()) for f in ("set.json","pred.json",fine_file)]
        freeze.update((path/"set.json").read_bytes())
        individual[cc]=digest(path/"set.json")
        route=release["routes"][cc]["detector"]
        versions=("active","v1","v2","v3") if route=="v3" else ("active","v1","v2")
        series={name:[] for name in (*versions,"fine")}
        floor=release["routes"][cc].get("addition_floor")
        if floor is not None:
            from tsr_fusion import merge
            series["merged"]=[]
        if not rows or set(pred)!=set(classified) or set(pred)!={r["sha"] for r in rows}:
            raise ValueError(cc+" missing frames")
        for row in rows:
            key=row["sha"]
            if key in seen or digest(path/(key+".jpg"))!=key or digest(path/(key+".xml"))!=row["xml"]:
                raise ValueError(cc+" duplicate or changed source")
            seen.add(key)
            import xml.etree.ElementTree as ET
            doc=ET.parse(path/(key+".xml"))
            attrs_list=[o.attrib for o in doc.findall(".//TrafficSign/Object")
                        if o.get("labelType","POS")=="POS" and o.get("isVirtualScene","false")!="true"]
            if attrs_list!=row["objects"]:
                raise ValueError("source annotation mismatch")
            gt=[]
            for attrs in row["objects"]:
                box=bounds(attrs)
                if min(box[2]-box[0],box[3]-box[1])>=8:
                    gt.append(dict(box=box,code=map_xml_object_to_class(attrs)))
            for name in versions:
                series[name].append((gt,candidates(pred[key][name],.35)))
            expected=series[route][-1][1]
            if floor is not None:
                expected=merge(series["active"][-1][1],expected,floor,release["detectors"][route]["file"])
                series["merged"].append((gt,expected))
            hits=classified[key]
            if (any(h["country"]!=cc or h["tsr_release"]!=pin for h in hits)
                    or [h["box"] for h in hits]!=[h["box"] for h in expected]):
                raise ValueError(cc+" classification evidence mismatch")
            series["fine"].append((gt,hits))
        positives=sum(bool(g) for g,h in series["fine"])
        status=dict(route=route,positive=positives,negative=sum(not r["objects"] for r in rows),
                    independent=bool(training_ids) and not any(r["sha"] in training_ids or r["group"] in training_groups for r in rows),split="external" if cc in ("AT","CN","CZ","DE") else
                    "single_batch" if cc=="SK" else "development_holdout",fine=fine_score(series["fine"]))
        status.update({key:score(series[key]) for key in versions})
        status["addition_floor"]=floor
        status["unmapped_assets"]=sorted(set(release["routes"][cc]["labels"])-{"Other"}-
                                         {k for k,v in release["routes"][cc]["assets"].items() if v.get("approved")})
        status["blockers"]=blockers(status)
        result[cc]=status
    return dict(release=pin,frozen_sha256=freeze.hexdigest(),freeze_by_country=individual,countries=result,
                passed=all(not row["blockers"] for row in result.values()))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("--fine-file",default="fine.json")
    parser.add_argument("--training",type=Path,nargs="+")
    args=parser.parse_args()
    print(json.dumps(evaluate(args.root,args.manifest,args.fine_file,args.training),indent=2,allow_nan=False))
