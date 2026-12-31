"""Recompute paired records from model evidence. Do not infer training isolation from filenames."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_country import COUNTRIES,Release,digest
from tsr_mining import candidates
from tsr_fusion import merge
from tsr_acceptance import score,blockers


def read(path):
    return json.loads(path.read_bytes())


def report(base,manifest):
    bundle=Release(manifest,manifest.parent.name,evaluation=True)
    raw=read(base/"final-report.json")
    if raw["release"]!=bundle.pin:
        raise ValueError("wrong release")
    sim=read(base/"sim-final.json")
    results={}
    seen=set()
    catalog=read(base/"assets/scored.json")
    freeze=hashlib.sha256()
    for cc in COUNTRIES:
        dirs=[base/(cc+"_test")]
        if cc=="TH":
            dirs.append(base/"TH_reserve")
        route=bundle.data["routes"][cc]
        policy=route["detector"]
        floor=route["addition_floor"]
        series={k:[] for k in ("active","v1","v2","merged","before","after")}
        for folder in dirs:
            inputs=read(folder/"selected.json")
            freeze.update((folder/"selected.json").read_bytes())
            originals=read(folder/"full-before.json")
            integrated=read(folder/"final-inference.json")
            models={k:read(folder/("gpu-"+k+".json")) for k in ("active","v1","v2")
                    if (folder/("gpu-"+k+".json")).exists()}
            for row in inputs:
                key=row["sha"]
                if key in seen or digest(folder/(key+".jpg"))!=key:
                    raise ValueError("duplicate or changed source")
                seen.add(key)
                gt=row["objects"]
                new=integrated[key]
                if any(h["tsr_release"]!=bundle.pin or h["country"]!=cc for h in new):
                    raise ValueError("mixed routes")
                if "active" in models:
                    for role,data in models.items():
                        series[role].append((gt,candidates(data[key],.35)))
                    series["merged"].append((gt,new))
                original=originals[key]
                extra=[h for h in new if h.get("added_by_country")]
                series["before"].append((gt,original))
                series["after"].append((gt,merge(original,extra,floor,policy)))
        counts=sim[cc]
        row=dict(route=policy,addition_floor=floor,independent=False,
                 positive=sum(bool(t) for t,_ in series["after"]),negative=sum(not t for t,_ in series["after"]),
                 assets=len(route["assets"]),asset_candidates=len(catalog[cc]["candidates"]),
                 fine=raw["countries"][cc+"_test"]["fine"],
                 simulation_accepted=False,sim_recheck=counts)
        row.update({k:score(values) for k,values in series.items()})
        row["unmapped_assets"]=sorted(set(route["labels"])-{"Other"}-
                {k for k,v in route["assets"].items() if v.get("approved")})
        row["full_drops"]=[field+"."+metric for field in ("frame","iou50","iou75","iou85")
                            for metric in ("p","r") if row["after"][field][metric]<row["before"][field][metric]]
        row["blockers"]=blockers(row)
        results[cc]=row
    if raw["frames"]!=len(seen):
        raise ValueError("coverage mismatch")
    return dict(release=bundle.pin,frozen_sha256=freeze.hexdigest(),countries=results,
                simulation=sim,stress={k:v for k,v in raw.items() if k!="countries"},
                challenge={cc:read(base/(cc+"_quality.json")) for cc in ("CN","BR")},
                thailand_reserve=raw["countries"]["TH_reserve"],passed=False,
                status="candidate only, missing independent provenance and business approvals")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("manifest",type=Path)
    args=parser.parse_args()
    print(json.dumps(report(args.root,args.manifest),indent=2,allow_nan=False))
