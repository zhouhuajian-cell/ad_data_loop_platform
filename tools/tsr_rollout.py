"""Independently certify, pin and roll back a country, keeping running SDKs immutable."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile

if __package__:
    from .tsr_country import COUNTRIES, PRIORITY, Release, RouteTable, checked, digest
    from .tsr_acceptance import blockers
    from .tsr_release_check import paired
else:
    from tsr_country import COUNTRIES, PRIORITY, Release, RouteTable, checked, digest
    from tsr_acceptance import blockers
    from tsr_release_check import paired


def write_once(folder, obj):
    raw=json.dumps(obj,ensure_ascii=False,sort_keys=True,allow_nan=False).encode()
    sha=hashlib.sha256(raw).hexdigest()
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/(sha+".json")
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    try:
        try:
            os.link(f.name,path)
        except FileExistsError:
            if digest(path)!=sha:
                raise ValueError("existing immutable record changed")
    finally:
        Path(f.name).unlink()
    return path.resolve(),sha


def reasons(bundle,cc,data):
    if data.get("release")!=bundle.pin or data.get("country")!=cc or not data.get("frozen_sha256"):
        return ["identity"]
    row=copy.deepcopy(data["metrics"])
    route=bundle.data["routes"][cc]
    if (row["route"]!=route["detector"] or row.get("addition_floor")!=route.get("addition_floor")
            or (route.get("addition_floor") is not None and "merged" not in row)):
        return ["policy"]
    row["unmapped_assets"]=sorted(set(route["labels"])-{"Other"}-
        {k for k,v in route["assets"].items() if v.get("approved") is True})
    for name in ("fine_reference","frame_mining","clip_mining"):
        row.pop(name,None)
    row["simulation_accepted"]=False
    proof=data.get("evidence") or {}
    if proof:
        if any(proof.get(k)!=data[k] for k in ("country","release","frozen_sha256")):
            return ["evidence_identity"]
        for name in ("fine_reference","frame_mining","clip_mining"):
            if proof.get(name):
                row[name]=paired(proof[name])
        sim=proof.get("simulation",{})
        row["simulation_accepted"]=(sim.get("approved") is True and sim.get("tested",0)>0
            and sim.get("verified",0)>=sim["tested"] and sim.get("previous_pass_lost")==0)
    bad=blockers(row)
    if not row.get("frame_mining") or row.get("full_drops"):
        bad.append("paired_replay")
    if not any(item.get("truth") is False and item.get("native_frame") is True and item.get("independent") is True for item in proof.get("frame_mining",[])):
        bad.append("negative_frames")
    gpu=proof.get("gpu",{})
    if gpu.get("oom")!=0 or gpu.get("minimum_free_mib",0)<1536 or gpu.get("real_job_verified") is not True:
        bad.append("gpu")
    if not proof.get("training_audit_sha256") or not proof.get("negative_review_sha256"):
        bad.append("provenance")
    for key in ("active", "v1", "merged" if "merged" in row else row["route"]):
        for field in ("frame","iou50","iou75","iou85"):
            value=row[key][field]
            for name in ("p","r"):
                v=value.get(name)
                if type(v) not in (float,int) or not 0<=v<=1:
                    bad.append("invalid_metric")
    return sorted(set(bad))


def validate(bundle,entry):
    path=Path(entry["approval"])
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=entry["approval_sha256"]:
        raise ValueError("country approval changed")
    record=json.loads(raw)
    cc=entry["country"]
    if cc not in COUNTRIES or entry["release"]!=bundle.pin or reasons(bundle,cc,record):
        raise ValueError("country release not qualified")
    for item in bundle.data["routes"][cc]["assets"].values():
        if item.get("approved"):
            checked(bundle.root,item)
    return cc


def assess(manifest,report,out,selected,proofs=None):
    """Missing evidence in one country must never qualify or disqualify another."""
    bundle=Release(manifest,manifest.parent.name,evaluation=True)
    raw=json.loads(report.read_bytes())
    if raw.get("release")!=bundle.pin:
        raise ValueError("wrong release")
    qualified={}
    failures={}
    for cc in PRIORITY:
        if cc not in selected:
            continue
        try:
            proof=proofs/(cc+".json") if proofs else None
            record=dict(country=cc,release=bundle.pin,metrics=raw["countries"][cc],
                        frozen_sha256=raw.get("freeze_by_country",{}).get(cc),
                        evidence=json.loads(proof.read_bytes()) if proof and proof.exists() else None)
            blocked=reasons(bundle,cc,record)
            if blocked:
                failures[cc]=blocked
                continue
            path,sha=write_once(out/"approvals"/cc,record)
            entry=dict(country=cc,manifest=str(manifest.resolve()),release=bundle.pin,
                       approval=str(path),approval_sha256=sha)
            validate(bundle,entry)
            qualified[cc]=entry
        except (OSError,KeyError,TypeError,ValueError,IndexError) as exc:
            failures[cc]=[str(exc)]
    return qualified,failures


def update(root,changes,expected):
    """Compare-and-swap one generation under a process lock; use only for new jobs."""
    import fcntl
    root.mkdir(exist_ok=True,parents=True)
    current=root/"current"
    with (root/"publish.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        previous=current.read_text().strip() if current.exists() else ""
        if previous and (len(previous)!=64 or any(c not in "0123456789abcdef" for c in previous)):
            raise ValueError("invalid generation ID")
        if previous!=expected:
            raise RuntimeError("country routing changed concurrently")
        routes=dict.fromkeys(COUNTRIES,"production")
        if previous:
            path=root/"generations"/(previous+".json")
            if digest(path)!=previous:
                raise ValueError("invalid prior generation")
            routes=json.loads(path.read_bytes())["countries"]
        if not changes or not set(changes)<=set(COUNTRIES):
            raise ValueError("invalid change set")
        for cc,entry in changes.items():
            if entry!="production" and entry.get("country")!=cc:
                raise ValueError("approval does not cover requested country")
        routes.update(changes)
        path,sha=write_once(root/"generations",dict(format="tsr-routes-1",countries=routes,parent=previous))
        RouteTable(path,sha)
        with tempfile.NamedTemporaryFile(dir=root,mode="w",delete=False) as f:
            f.write(sha)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name,current)
        return path,sha


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--manifest",type=Path)
    parser.add_argument("--report",type=Path)
    parser.add_argument("--evidence",type=Path)
    parser.add_argument("--countries",nargs="+",choices=COUNTRIES,default=PRIORITY)
    parser.add_argument("--expected",default="")
    parser.add_argument("--rollback",choices=COUNTRIES)
    parser.add_argument("--publish",action="store_true")
    args=parser.parse_args()
    if args.rollback:
        changes={args.rollback:"production"}
    else:
        if not args.manifest or not args.report:
            parser.error("manifest and report are required")
        changes,failed=assess(args.manifest,args.report,args.root,args.countries,args.evidence)
        print(json.dumps(dict(eligible=list(changes),blocked=failed),ensure_ascii=False))
    if args.publish and changes:
        print(*update(args.root,changes,args.expected))
    raise SystemExit(0 if changes else 1)
