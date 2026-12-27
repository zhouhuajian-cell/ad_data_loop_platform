"""Compare detector outputs across sources at one operating point. Never changes a threshold."""
from collections import defaultdict, Counter
from pathlib import Path
import argparse
import json
import sys
from PIL import Image

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_acceptance import score,pairs
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked,PINS
from tsr_country import digest
from tsr_mining import iou

BINS=("<8","8-16","16-32",">=32")


def read(f):
    return json.loads(f.read_bytes())


def stats(rows):
    grouped=defaultdict(Counter)
    for gt,hits,size in rows:
        matched={id(t) for t,_,_ in pairs(gt,hits,.5)}
        for t in gt:
            x,y,r,b=t["box"]
            side=min(r-x,b-y)*1152/max(size)
            bucket=BINS[int(side>=8)+int(side>=16)+int(side>=32)]
            grouped[bucket]["n"]+=1
            if id(t) in matched:
                grouped[bucket]["tp"]+=1
            elif not any(iou(t["box"],h["box"])>0 for h in hits):
                grouped[bucket]["disjoint"]+=1
    return dict(frames=len(rows),by_size={k:dict(n=v["n"],tp=v["tp"],disjoint=v["disjoint"],r=v["tp"]/v["n"])
                                        for k,v in grouped.items()},
                iou50=score([(gt,hits) for gt,hits,_ in rows])["iou50"])


def run(v,rc):
    joint=read(rc/"joint-44/joint.json")
    external=read(rc/"run-44/external/paired.json")
    data=rc/"full-gt"
    if (joint["detector"]!=external["weights"][1] or joint["thresholds"][0]!=external["threshold"]
            or external["threshold"]!=.35 or external["test"]!=PINS["holdout-all/test.json"]):
        raise ValueError("unpaired operating point")
    meta=read(data/"prepare.json")
    sizes={r["sha"]:r["size"] for r in map(json.loads,checked(data,"manifest.jsonl",meta["manifest_sha"]).splitlines())
           if r["split"]=="val" and r["kind"]=="full"}
    truth=json.loads(checked(v,"holdout-all/test.json",external["test"]))
    gt={r["sha"]:r["objects"] for items in truth.values() for r in items}
    if set(gt)&set(sizes):
        raise ValueError("cross-source overlap")
    native=defaultdict(list)
    public=defaultdict(list)
    for r in map(json.loads,(rc/"joint-44/evidence.jsonl").open()):
        native[r["country"]].append((r["gt"],r["after"],sizes[r["sha"]]))
    for r in map(json.loads,(rc/"run-44/external/paired.jsonl").open()):
        if r["cc"] in native:
            with Image.open(v/"holdout-all"/(r["sha"]+".jpg")) as im:
                public[r["cc"]].append((gt[r["sha"]],r["hits"]["full1152"],im.size))
    report=dict(detector=joint["detector"],size=1152,threshold=.35,diagnostic_only=True,
                missing=sorted(set(truth)-set(native)),countries={})
    for cc in native:
        a,b=stats(native[cc]),stats(public[cc])
        if (a["iou50"]!=joint["countries"][cc]["after"]["detection"]["iou50"]
                or b["iou50"]!=external["countries"][cc]["full1152"]["iou50"]):
            raise ValueError("inconsistent detector counts")
        report["countries"][cc]=dict(internal=a,external=b)
    a,b=[stats([entry for group in source.values() for entry in group]) for source in (native,public)]
    report.update(internal=a,external=b)
    for attr,groups in (("size", [report]),("country_size",report["countries"].values())):
        total=expected=observed=0
        for row in groups:
            for key,bucket in row["external"]["by_size"].items():
                inside=row["internal"]["by_size"].get(key)
                if inside:
                    total+=bucket["n"]
                    expected+=inside["r"]*bucket["n"]
                    observed+=bucket["tp"]
        report[attr]=dict(matched_support=total,expected=expected/total,actual=observed/total)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("v3",type=Path)
    p.add_argument("rc4",type=Path)
    a=p.parse_args()
    result=run(local_root(a.v3),local_root(a.rc4))
    with (local_root(Path.cwd())/"domain.json").open("x") as f:
        json.dump(result,f,indent=2,allow_nan=False)
