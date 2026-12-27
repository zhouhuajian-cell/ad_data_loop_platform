"""Post-lock cross-fleet score. Never select a threshold, model or release from this test."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import os
import numpy as np

from tsr_country import digest
from tsr_mining import candidates
from tsr_native_replay import assess, summarize
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_rc4_full import encode
from tsr_rc8 import POLICY
from tsr_rc8_forward import NEGATIVE,PANELS
from tsr_rc8_gt import new_dir
from tsr_fleet_sample import VERSION,NATIONAL,CAP
from tsr_fleet_replay import SCRIPT as REPLAY,registered,frozen
from tsr_fleet_blind import SCRIPT as BLIND
from perception_engine import recover_sign_fronts

SCRIPT=Path(__file__).resolve()
LEVELS=("iou50","frame","localized","iou75")
METHODS={"single":"raw at 0.35","recovered":"frozen multi-view and verification"}
FACE="8a04edc77a1ae6cce15d27e5704c5ff9aea903382ab6b49e1c19b9bb96518899"


def policy(base,key,weight):
    if key not in ("rc5","rc8"):
        raise ValueError("evaluation only for finalized weights")
    run=base/"chain01"
    path=run/(key+"-calibration")/"policy.json"
    meta=json.loads(path.read_bytes())
    machine=run/(key+"-raw")/"ready.json"
    machine_data=json.loads(machine.read_bytes())
    features=run/(key+"-features")/"ready.json"
    params=meta["choice"]["params"]
    if (machine_data["weight"]!=weight or machine_data["code"]!=key
            or meta["data"]!="calibration" or meta["face"]!=FACE or meta["background"]!=NEGATIVE
            or meta["panels"]!=PANELS or meta["choice"]["empty"]!=85
            or params["version"]!=POLICY or meta["features"]!=digest(features)
            or meta["detector"]!=digest(machine) or meta["approved"] or not meta["validation_only"]
            or meta["method"]!=digest(base/"pkg01/tsr_rc8_eval.py")):
        raise ValueError("unregistered operating point")
    return params,digest(path)


def references(pool,token,labels,lock):
    rows=frozen(pool,token)
    entry=json.loads(checked(labels,"ready.json",lock))
    if (entry["pool"]!=token or entry["review"]!="assistant_visual" or not entry["weak"]
            or not entry["validation_only"] or entry["approved"] or entry["step"]!="lock"
            or entry["version"]!=VERSION or entry["code"]!=digest(BLIND)):
        raise ValueError("unverified annotations")
    marks=list(map(json.loads,checked(labels,"blind.jsonl",entry["evidence"]).splitlines()))
    if len(marks)!=len(rows) or len(rows)!=entry["count"]:
        raise ValueError("incomplete references")
    for r,g in zip(rows,marks):
        if g["sha"]!=r["sha"] or g["name"]!=r["name"]:
            raise ValueError("image identity changed")
        r["usable"]=g["usable"]
        r["labels"]=g["labels"]
    return rows


def load_predictions(base,folders,pin,rows,require_fusion):
    seen=defaultdict(dict)
    meta={}
    for folder in folders:
        info=json.loads((folder/"ready.json").read_bytes())
        key=info["code"]
        if key not in meta:
            path,identity,side=registered(base,key)
            if digest(path)!=identity:
                raise ValueError("weight changed")
            meta[key]=dict(parts={},weight=identity,side=side,mode=info["mode"],heads=info["heads"],
                           source=info["source"],shards=info["shards"])
        cfg=meta[key]
        if (info["version"]!=VERSION or info["pool"]!=pin or info["device"]!="cpu" or info["preview"]
                or not info["validation_only"] or info["approved"] or info["source"]!=digest(REPLAY)
                or not info["indices"] or info["total"]!=len(rows) or info["size"]!=cfg["side"]
                or any(cfg[k]!=info[k] for k in ("weight","mode","heads","shards"))
                or info["shards"]<1 or info["count"]<=0):
            raise ValueError("unverified shard")
        data=checked(folder,"detections.jsonl",info["sha"])
        results=list(map(json.loads,data.splitlines()))
        expected=[k for k in range(len(rows)) if k%info["shards"] in info["indices"]]
        if expected!=[item["index"] for item in results] or len(results)!=info["count"]:
            raise ValueError("partial, reordered or duplicated shard")
        cfg["parts"][folder.name]=digest(folder/"ready.json")
        for r in results:
            i=r["index"]
            if (r["sha"]!=rows[i]["sha"] or i in seen[key] or r["size"]!=[1920,1080]
                    or (info["mode"]=="tiles" and (info["heads"]!=FACE or "verified" not in r))):
                raise ValueError("image mismatch or missing evidence")
            seen[key][i]=r
    for key,cfg in meta.items():
        samples=seen[key]
        if set(samples)!=set(range(len(rows))):
            raise ValueError("missing images in model "+key)
        fusion=require_fusion and key in ("rc5","rc8")
        if fusion:
            if cfg["mode"]!="tiles":
                raise ValueError("no full verification outputs")
            params,sha=policy(base,key,cfg["weight"])
            cfg.update(params=params,policy=sha)
        for i,r in enumerate(rows):
            if not r["usable"]:
                continue
            g=r["labels"]
            obj=samples[i]
            r[key]=assess(g,candidates(obj["primary"],.35))
            if fusion:
                r[key+"_front"]=assess(g,recover_sign_fronts(obj["verified"],params,cfg["weight"]))
    return meta


def strata(r):
    cc=r["country"]
    if cc=="RO":
        zone="RO"
    elif cc in NATIONAL:
        zone="transfer7"
    else:
        zone="seen"
    light="dim" if r["brightness"]<60 else "regular"
    keys=["all","vehicle/"+r["vehicle"],"country/"+cc,"cohort/"+r["cohort"],
          "scope/"+zone,"light/"+light,"scope-light/"+zone+"/"+light,"date/"+r["vehicle"]+"/"+r["day"]]
    if r["vehicle"]=="LYNK01-001":
        keys.append("lynk/"+zone)
    return keys


def measures(rows,key):
    metrics=summarize(rows,key)
    metrics["days"]=len({(r["vehicle"],r["day"]) for r in rows})
    metrics["ignored"]=sum(r[key]["ignored"] for r in rows)
    metrics["empty_fpr"]=metrics["frame"]["fp"]/metrics["empty"] if metrics["empty"] else None
    metrics["fp_per_image"]=metrics["iou50"]["fp"]/len(rows)
    for a,b in ((0,16),(16,32),(32,64),(64,100000)):
        n=miss=0
        for r in rows:
            for box in r["labels"]["front"]:
                if a<=min(box[2]-box[0],box[3]-box[1])<b:
                    n+=1
                    miss+=int(box in r[key]["missed"])
        metrics["size_"+str(a)]=dict(n=n,missed=miss,r=1-miss/n if n else None)
    return metrics


def clustered(rows,key,replicates=2000):
    # Resample acquisition days within each country. Do not imply that frames are iid.
    by_country=defaultdict(lambda:defaultdict(lambda:np.zeros(6,dtype=int)))
    for r in rows:
        h=r[key]
        t=bool(r["labels"]["front"])
        a=bool(h["boxes"])
        by_country[r["country"]][r["day"]]+=np.array([h["matched"],len(h["fp"]),len(h["missed"]),
                                                       int(t and a),int(a and not t),int(t and not a)])
    if sum(len(d) for d in by_country.values())<6 or any(len(d)<2 for d in by_country.values()):
        return None
    rng=np.random.default_rng(20261227)
    total=np.zeros((replicates,6),dtype=int)
    for cc,groups in sorted(by_country.items()):
        array=np.array([groups[d] for d in sorted(groups)])
        total+=array[rng.integers(0,len(array),size=(replicates,len(array)))].sum(axis=1)
    def interval(t,d):
        ok=d>0
        return np.quantile(t[ok]/d[ok],[.025,.975]).tolist() if ok.sum()>.95*replicates else None
    return {name:interval(total[:,a],total[:,a]+total[:,b]) for name,a,b in (
        ("box_p",0,1),("box_r",0,2),("frame_p",3,4),("frame_r",3,5))}


def table(path,metrics):
    with path.open("x",newline="",encoding="utf-8-sig") as file:
        w=csv.writer(file)
        w.writerow(["scope","method","frames","days","negative","level","tp","fp","fn","P","R",
                    "empty_false_rate","ad_areas","ad_FP","rear_areas","rear_FP","ignored","mean_matched_iou",
                    "under16_n","under16_recall","16to32_n","16to32_recall","32to64_n","32to64_recall","64up_n","64up_recall"])
        for group,methods in metrics.items():
            for key,score in methods.items():
                for level in LEVELS:
                    w.writerow([group,key,score["frames"],score["days"],score["empty"],level,
                                *(score[level][k] for k in ("tp","fp","fn","p","r")),
                                *(score[k] for k in ("empty_fpr","ad_areas","ad_fp","rear_areas","rear_fp",
                                                    "ignored","mean_iou_matched")),
                                *(score["size_"+str(t)][k] for t in (0,16,32,64) for k in ("n","r"))])


def evaluate(base,pool,token,truth,lock,folders,out,full):
    rows=references(pool,token,truth,lock)
    models=load_predictions(base,folders,token,rows,full)
    keys=list(models)
    if full:
        if not {"rc5","rc8","rc4","production"}<=set(keys):
            raise ValueError("cannot claim a full comparison")
        keys+=["rc5_front","rc8_front"]
    groups=defaultdict(list)
    pairs=out/"paired.jsonl"
    with pairs.open("xb") as f:
        for r in rows:
            if not r["usable"]:
                continue
            for title in strata(r):
                groups[title].append(r)
            f.write(encode({k:r[k] for k in ["name","sha","vehicle","country","cohort","day",
                                             "brightness","labels",*keys]}))
    scores={}
    for name,items in sorted(groups.items()):
        scores[name]={}
        for key in keys:
            values=measures(items,key)
            if not name.startswith("date/"):
                values["interval"]=clustered(items,key)
            scores[name][key]=values
    table(out/"metrics.csv",scores)
    missing=[k for k in CAP if "country/"+k not in scores]
    result=dict(version=VERSION,pool=token,review=lock,models=models,weak=True,approved=[],validation_only=True,
                methods=METHODS,has_fusion=full,measured=scores,source=digest(SCRIPT),frozen=len(rows),
                assessed=len(groups["all"]),missing=missing,details=digest(pairs),metrics=digest(out/"metrics.csv"))
    (out/"report.json").write_bytes(encode(result))
    print("fleet",len(groups["all"]),keys,missing,digest(out/"report.json"),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("base","pool","truth","out"):
        p.add_argument(key,type=Path)
    p.add_argument("pin")
    p.add_argument("lock")
    p.add_argument("folders",type=Path,nargs="+")
    p.add_argument("--full",action="store_true")
    a=p.parse_args()
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise RuntimeError("no GPU for reporting")
    evaluate(local_root(a.base),local_root(a.pool),a.pin,local_root(a.truth),a.lock,
             list(map(local_root,a.folders)),new_dir(a.out),a.full)
