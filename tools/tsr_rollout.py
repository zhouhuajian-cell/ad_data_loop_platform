"""Independently certify, pin and roll back a country, keeping running SDKs immutable."""
import argparse
import copy
import hashlib
import json
import math
import os
import re
from pathlib import Path
import tempfile

if __package__:
    from .tsr_country import COUNTRIES, PRIORITY, Release, RouteTable, checked, digest
    from .tsr_acceptance import blockers, RC3_VERSION
    from .tsr_release_check import paired
else:
    from tsr_country import COUNTRIES, PRIORITY, Release, RouteTable, checked, digest
    from tsr_acceptance import blockers, RC3_VERSION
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


def _v4_evidence(proof):
    """Derive hard-negative acceptance from paired human reviews, never a report flag."""
    bad=[]
    for field in ("training_audit_sha256","negative_review_sha256","frozen_sha256"):
        value=proof.get(field)
        if not isinstance(value,str) or not re.fullmatch("[0-9a-f]{64}",value):
            bad.append("provenance")
    negatives={"ad":[],"back":[]}
    for item in proof.get("frame_mining",[]):
        kind=item.get("negative_kind")
        if kind in negatives:
            if (item.get("truth") is not False or item.get("independent") is not True
                    or item.get("native_frame") is not True or item.get("reviewed") is not True):
                bad.append("invalid_negative_review")
            else:
                negatives[kind].append(item)
    for kind,items in negatives.items():
        if not items or sum(r["after"] for r in items)>sum(r["before"] for r in items):
            bad.append(kind+"_negative_replay")
    verified=not bad
    gpu=proof.get("gpu",{})
    free=gpu.get("minimum_free_mib")
    if (type(gpu.get("oom")) is not int or type(free) not in (int,float)
            or (type(free) is float and not math.isfinite(free))):
        bad.append("gpu")
    sim=proof.get("simulation",{})
    if (not all(type(sim.get(k)) is int for k in ("tested","verified","previous_pass_lost"))
            or sim["verified"]!=sim["tested"]):
        bad.append("simulation")
    return bad,verified


def hard_review_digest(proof):
    """Bind paired, human-reviewed records to this country, release and frozen data."""
    payload={field:proof[field] for field in
             ("country","release","scope","frozen_sha256","frame_mining")}
    return hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False,
                                    allow_nan=False,separators=(",",":")).encode()).hexdigest()


def _rc3_evidence(proof):
    """Account for hard false positives and missed true signs independently."""
    if proof.get("scope")!="auto_front":
        return ["review_not_automatic"]
    if proof.get("hard_review_sha256")!=hard_review_digest(proof):
        return ["hard_review_digest"]
    outcomes={"ad":False,"back":False,"gray_front":True,"night_electronic":True}
    groups={key:[] for key in outcomes}
    seen=set()
    for item in proof["frame_mining"]:
        # Ordinary frames contribute to paired P/R too. A manual review flag
        # must not count as a successful automatic detection in that metric.
        decision=item.get("after_decision")
        if (decision not in ("front","review","back","reject","none")
                or item.get("after") is not (decision=="front")):
            return ["review_not_automatic"]
        negative=item.get("negative_kind")
        positive=item.get("positive_kind")
        if negative not in groups and positive not in groups:
            continue
        kind=positive or negative
        source=item.get("source_sha256")
        if (kind not in groups or (positive is not None and negative is not None)
                or (positive is not None)!=outcomes[kind] or item.get("truth") is not outcomes[kind]
                or item.get("review_source")!="human"
                or not all(item.get(k) is True for k in ("reviewed","independent","native_frame"))
                or any(item.get(k) for k in ("synthetic","pseudo_label","review_only","simulation_only"))
                or not isinstance(source,str) or not re.fullmatch("[0-9a-f]{64}",source)
                or source in seen or item.get("country",proof["country"])!=proof["country"]):
            return ["invalid_hard_review"]
        seen.add(source)
        groups[kind].append(item)
    bad=[]
    for kind,items in groups.items():
        if not items:
            bad.append(kind+"_missing_truth")
        elif sum(i["after"]==outcomes[kind] for i in items)<sum(i["before"]==outcomes[kind] for i in items):
            bad.append(kind+"_regression")
    return bad


def reasons(bundle,cc,data):
    if data.get("release")!=bundle.pin or data.get("country")!=cc or not data.get("frozen_sha256"):
        return ["identity"]
    row=copy.deepcopy(data["metrics"])
    route=bundle.data["routes"][cc]
    v4=route["detector"]=="v4"
    version=bundle.data.get("v4",{}).get("version","") if v4 else ""
    rc3=version==RC3_VERSION
    if v4 and not isinstance(row,dict):
        return ["invalid_metric"]
    if rc3 or str(version).startswith("tsr-global-4.0-rc2"):
        if row.get("scope")!="auto_front" or row.get("graded") is not True:
            return ["review_not_automatic"]
    if rc3 and row.get("version")!=version:
        return ["candidate_version"]
    if v4 and any(row.get(k) for k in ("diagnostic_only","validation_only","review_only")):
        return ["diagnostic_only"]
    if (row["route"]!=route["detector"] or row.get("addition_floor")!=route.get("addition_floor")
            or (route.get("addition_floor") is not None and "merged" not in row)):
        return ["policy"]
    row["unmapped_assets"]=sorted(set(route["labels"])-{"Other"}-
        {k for k,v in route["assets"].items() if v.get("approved") is True})
    for name in ("fine_reference","frame_mining","clip_mining"):
        row.pop(name,None)
    row["simulation_accepted"]=False
    proof=data.get("evidence") or {}
    if v4 and (not isinstance(proof,dict)
               or not all(isinstance(proof.get(k),dict) for k in ("simulation","gpu"))
               or not all(isinstance(proof.get(k),list) for k in ("fine_reference","frame_mining","clip_mining"))):
        return ["missing_evidence"]
    if proof:
        if any(proof.get(k)!=data[k] for k in ("country","release","frozen_sha256")):
            return ["evidence_identity"]
        for name in ("fine_reference","frame_mining","clip_mining"):
            if proof.get(name):
                row[name]=paired(proof[name])
        sim=proof.get("simulation",{})
        row["simulation_accepted"]=(sim.get("approved") is True and sim.get("tested",0)>0
            and sim.get("verified",0)>=sim["tested"] and sim.get("previous_pass_lost")==0)
    bad=[]
    if v4:
        bad,row["verified_ad_rear_negatives"]=_v4_evidence(proof)
        if rc3:
            hard=_rc3_evidence(proof)
            row["hard_truth_verified"]=not hard
            bad.extend(hard)
    bad.extend(blockers(row))
    if not row.get("frame_mining") or row.get("full_drops"):
        bad.append("paired_replay")
    if not any(item.get("truth") is False and item.get("native_frame") is True and item.get("independent") is True for item in proof.get("frame_mining",[])):
        bad.append("negative_frames")
    gpu=proof.get("gpu",{})
    if gpu.get("oom")!=0 or gpu.get("minimum_free_mib",0)<1536 or gpu.get("real_job_verified") is not True:
        bad.append("gpu")
    if not proof.get("training_audit_sha256") or not proof.get("negative_review_sha256"):
        bad.append("provenance")
    if v4:
        # blockers() checked the candidate and all required references, including support.
        return sorted(set(bad))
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
            if (bundle.data["routes"][cc]["detector"]=="v4"
                    and any(raw.get(k) for k in ("diagnostic_only","validation_only","review_only"))):
                raise ValueError("diagnostic_only")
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
