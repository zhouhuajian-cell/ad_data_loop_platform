"""Build a release approval only from a complete, independently reviewed regression run."""
import argparse
import json
from pathlib import Path

if __package__:
    from .tsr_acceptance import blockers,metric
    from .tsr_country import COUNTRIES,Release,digest
else:
    from tsr_acceptance import blockers,metric
    from tsr_country import COUNTRIES,Release,digest


def paired(items):
    if not items or len({r["id"] for r in items})!=len(items):
        raise ValueError("missing or duplicate observations")
    if any(type(item[key]) is not bool for item in items for key in ("truth","before","after")):
        raise ValueError("missing review decisions")
    if len({item["truth"] for item in items})<2:
        raise ValueError("both positives and negatives required")
    return {key:metric(sum(r[key] and r["truth"] for r in items),
                       sum(r[key] and not r["truth"] for r in items),
                       sum(not r[key] and r["truth"] for r in items))
            for key in ("before","after")}


def check(manifest,report,evidence=None,issue=False):
    bundle=Release(manifest,manifest.parent.name,evaluation=True)
    data=json.loads(report.read_bytes())
    if data["release"]!=bundle.pin or set(data["countries"])!=set(COUNTRIES):
        raise ValueError("wrong bundle or incomplete countries")
    extra=json.loads(evidence.read_bytes()) if evidence else {}
    if extra:
        if (extra["release"]!=bundle.pin or extra["frozen_sha256"]!=data["frozen_sha256"]
                or set(extra["countries"])!=set(COUNTRIES)):
            raise ValueError("mismatched acceptance evidence")
        data["evidence_sha256"]=digest(evidence)
    data["gpu_passed"]=bool(extra and extra["gpu"]["oom"]==0
                            and extra["gpu"]["minimum_free_mib"]>=1536
                            and extra["gpu"]["real_job_verified"] is True)
    for cc,row in data["countries"].items():
        route=bundle.data["routes"][cc]
        if (row["route"]!=route["detector"] or row.get("addition_floor")!=route.get("addition_floor")
                or (route.get("addition_floor") is not None and "merged" not in row)):
            raise ValueError("detector mismatch")
        row["unmapped_assets"]=sorted(set(route["labels"])-{"Other"}-
                                      {k for k,v in route["assets"].items() if v.get("approved")})
        if extra:
            evidence_cc=extra["countries"][cc]
            for name in ("fine_reference","frame_mining","clip_mining"):
                row[name]=paired(evidence_cc[name])
            row["simulation_accepted"]=bool(evidence_cc["simulation_accepted"] is True
                                             and data["simulation"][cc].get("verified",0)>0)
        row["blockers"]=blockers(row)
    data["passed"]=data["gpu_passed"] and all(not r["blockers"] for r in data["countries"].values())
    print(json.dumps({cc:r["blockers"] for cc,r in data["countries"].items()},ensure_ascii=False))
    if data["passed"] and issue:
        path=bundle.root/"approval.json"
        with path.open("x",encoding="utf8") as f:
            json.dump(data,f,ensure_ascii=False,sort_keys=True)
        print("TSR_COUNTRY_GATE_SHA256="+digest(path))
    return data["passed"]


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("manifest",type=Path)
    parser.add_argument("report",type=Path)
    parser.add_argument("--evidence",type=Path)
    parser.add_argument("--issue",action="store_true")
    raise SystemExit(0 if check(**vars(parser.parse_args())) else 1)
