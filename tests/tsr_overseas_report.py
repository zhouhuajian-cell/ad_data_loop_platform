"""Compile one freeze per country. Empty MTSD annotations and derived ROIs are not human votes."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_acceptance import score
from tsr_country import PRIORITY,Release,digest


def read(path):
    return json.loads(path.read_bytes())


def report(root, manifest):
    release=Release(manifest,manifest.parent.name,evaluation=True)
    stress=read(root/"run.json")
    if stress["release"]!=release.pin:
        raise ValueError("wrong stress version")
    roi=read(root/"scores.json")
    results={}
    freezes={}
    seen=set()
    for cc in PRIORITY:
        folder=root/cc
        route=release.data["routes"][cc]
        truth=read(folder/"selected.json")
        pair=read(folder/"active-vs-candidate.json")
        comparison=read(folder/"v1.json")
        keys=set(r["sha"] for r in truth)
        if len(keys)!=len(truth) or keys!=set(pair) or keys!=set(comparison) or keys&seen:
            raise ValueError("missing, duplicate or overlapping frames")
        seen.update(keys)
        for row in truth:
            if digest(folder/(row["sha"]+".jpg"))!=row["sha"]:
                raise ValueError("source changed")
        freezes[cc]=digest(folder/"selected.json")
        frames={r["sha"]:r["objects"] for r in truth}
        prior=score([(frames[k],comparison[k]) for k in frames])
        merged=score([(frames[k],pair[k]["after"]) for k in frames])
        old=score([(frames[k],pair[k]["before"]) for k in frames])
        drops=[name+"."+key for name in ("frame","iou50","iou75","iou85") for key in ("p","r")
               if old[name][key] is None or merged[name][key] is None or merged[name][key]<old[name][key]]
        refs=[]
        for source in ("reference","additional"):
            f=root/source/cc/"inventory.json"
            if f.is_file():
                refs.extend(read(f))
        blind=root/"blind"/cc/"evidence.json"
        blinded=read(blind) if blind.exists() else {}
        hits=read(root/(cc+"-sim-results.json"))
        if any(h["tsr_release"]!=release.pin or h["country"]!=cc for d in hits.values() for h in d["hits"]):
            raise ValueError("simulation version mismatch")
        accepted=sum(r["accepted"] for r in hits.values())
        results[cc]=dict(route=route["detector"],addition_floor=route["addition_floor"],
                         independent=False,positive=sum(bool(r) for r in frames.values()),negative=0,
                         empty_annotation=sum(not r for r in frames.values()),frames=len(frames),
                         active=old,v1=prior,merged=merged,drops=drops,
                         roi_count=roi[cc]["roi"],roi_fp_before=roi[cc]["negative_roi_old"]["frame"]["fp"],
                         roi_fp_after=roi[cc]["negative_roi_new"]["frame"]["fp"],
                         blind_count=len(blinded),blind_no_detection=sum(not v["new"] for v in blinded.values()),
                         sim_recheck=dict(n=len(hits),accepted=accepted),
                         references=len(refs),reference_labels=sorted({r["code"] for r in refs}),
                         template_count=len(route["assets"]),simulation_accepted=False)
        if route["detector"]=="v2":
            v2=read(folder/"v2.json")
            results[cc]["v2"]=score([(frames[k],v2[k]) for k in frames])
    return dict(release=release.pin,freeze_by_country=freezes,countries=results,
                stress={k:v for k,v in stress.items() if k!="countries"},
                note="No confirmed independent native negatives. No deployment authorization.")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("manifest",type=Path)
    args=parser.parse_args()
    print(json.dumps(report(args.root,args.manifest),indent=2,allow_nan=False))
