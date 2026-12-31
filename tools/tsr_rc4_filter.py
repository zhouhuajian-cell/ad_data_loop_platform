"""CPU-only test of a local face head on the frozen small-sign proposals.

Fit exclusively on the isolated training side. Only development examples choose the
operating point. Never promote a weak tag, use external labels for fitting, or publish.
"""
from pathlib import Path
import argparse
import json
from collections import defaultdict
import numpy as np
from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS, checked, sha
from tsr_v4_faces import Encoder, crop, KINDS, evidence, fit
from tsr_country import digest
from tsr_acceptance import score


def margin(z):
    return z[:,0]-np.max(z[:,1:],axis=1)


def calibrate(y,gaps):
    # Maximise the weaker of front retention and distractor rejection.
    # Include both rear and ad in the negative denominator.
    positive=np.asarray(y)==0
    if (len(gaps)!=len(y) or not positive.any() or positive.all() or not np.isfinite(gaps).all()):
        raise ValueError("invalid development evidence")
    def stats(cut):
        ok=gaps>=cut
        tpr=float(ok[positive].mean())
        tnr=float((~ok[~positive]).mean())
        return min(tpr,tnr),tpr+tnr,tpr,tnr,float(cut)
    _a,_b,retained,rejected,cut=max(stats(c) for c in sorted(set(gaps)))
    return dict(cut=cut,retained=retained,rejected=rejected)


def encode(rows,encoder):
    import cv2
    stamps=[]
    crops=[]
    def flush():
        stamps.append(encoder.encode(crops))
        crops.clear()
    for root,file,key,boxes in rows:
        image=checked(root,file,key)
        frame=cv2.imdecode(np.frombuffer(image,np.uint8),cv2.IMREAD_COLOR)
        for box in boxes:
            crops.append(crop(frame,box))
            if len(crops)==16:
                flush()
    if crops:
        flush()
    return np.concatenate(stamps)


def train(root,v,data,encoder,held,out):
    bundle=Path((root/"candidate.txt").read_text().strip())
    if digest(bundle)!=bundle.parent.name:
        raise ValueError("missing parent")
    policy=json.loads(checked(root,"policy.json",json.loads(bundle.read_bytes())["v4"]["policy"]["sha256"]))
    meta=json.loads(checked(root,"fit.json",policy["artifacts"]["fit.json"]))
    keys=meta["source_pins"]
    face=json.loads(checked(root,"real-training.json",keys["real-training.json"]))
    if digest(root/"real-features.npy")!=keys["real-features.npy"]:
        raise ValueError("training features changed")
    values=np.load(root/"real-features.npy",allow_pickle=False)[:,:768]/.65
    y=np.array([KINDS.index(i["label"]) for i in face])
    train=np.array([i["split"]=="train" for i in face])
    valid=np.array([i["split"]=="dev" for i in face])
    excluded={r["sha"] for r in face}
    if not np.all(train|valid) or excluded&held or len(values)!=len(face):
        raise ValueError("cross-split face evidence")
    if {r["sha"] for r in face if r["split"]=="train"} & {r["sha"] for r in face if r["split"]=="dev"}:
        raise ValueError("development overlap")
    full=json.loads((data/"prepare.json").read_bytes())
    raw=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    entries=defaultdict(list)
    for line in checked(data,"manifest.jsonl",full["manifest_sha"]).splitlines():
        row=json.loads(line)
        if row["kind"]!="full" or row["split"]!="train" or row["sha"] in excluded:
            continue
        if raw[row["sha"]]["split"]!="train" or row["sha"] in held or row["sha"]!=row["image_sha"]:
            raise ValueError("training overlap")
        entries[row["country"]].append(row)
    small=[]
    for cc,items in sorted(entries.items()):
        n=0
        for r in sorted(items,key=lambda row:sha(("face-"+row["sha"]).encode())):
            W,H=r["size"]
            for line in checked(data,"labels/train/"+r["name"]+".txt",r["label_sha"]).splitlines():
                cls,cx,cy,w,h=map(float,line.split())
                if int(cls)==5 or not 8<=min(w*W,h*H)<32:
                    continue
                box=[round(a) for a in ((cx-w/2)*W,(cy-h/2)*H,(cx+w/2)*W,(cy+h/2)*H)]
                small.append((data,"images/train/"+r["name"]+".jpg",r["sha"],[box]))
                n+=1
                break
            if n>=160:
                break
    print("train",len(small),"small GT and",int(train.sum()),"real exemplars",flush=True)
    extra=encode(small,encoder)
    params=fit(np.concatenate([values[train],extra]),np.concatenate([y[train],np.zeros(len(extra),int)]))
    calibration=calibrate(y[valid],margin(evidence(values[valid],params)))
    np.savez(out/"face.npz",**params)
    contract=dict(version="rc4-local-face-1",calibration=calibration,local_small=len(extra),mixed_train=int(train.sum()),
                  dev=int(valid.sum()),dataset=full["manifest_sha"],parent=bundle.parent.name,
                  head=digest(out/"face.npz"),encoder=policy["encoder"],test=PINS["holdout-all/test.json"],
                  code=digest(Path(__file__)),diagnostic_only=True)
    (out/"freeze.json").write_text(json.dumps(contract,indent=2))
    return params,contract


def run(root,v,data,paired,out,frozen=None,branch='pilot_tiles'):
    import cv2
    import torch
    torch.set_num_threads(5)
    cv2.setNumThreads(1)
    policy=json.loads((root/"policy.json").read_bytes())
    model=Path("/opt/ue5_releases/ae5cc6c-1797910931064/models")
    if any(digest(model/f)!=d for f,d in policy["encoder"].items()):
        raise ValueError("DINOv2 drift")
    encoder=Encoder(model,"cpu")
    truth=json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"]))
    held={r["sha"] for group in truth.values() for r in group}
    if frozen is None:
        params,pin=train(root,v,data,encoder,held,out)
    else:
        from io import BytesIO
        pin=json.loads((frozen/'freeze.json').read_bytes())
        if (pin["encoder"]!=policy["encoder"] or pin["test"]!=PINS["holdout-all/test.json"]
                or pin["dataset"]!=digest(data/"manifest.jsonl") or pin["version"]!="rc4-local-face-1"):
            raise ValueError("frozen verifier lineage mismatch")
        binary=checked(frozen,"face.npz",pin["head"])
        with np.load(BytesIO(binary),allow_pickle=False) as saved:
            if tuple(saved["kinds"])!=KINDS:
                raise ValueError("invalid class mapping")
            params={k:saved[k] for k in ("mean","coef")}
        (out/"freeze.json").write_bytes((frozen/"freeze.json").read_bytes())
        (out/"face.npz").write_bytes(binary)
    print(pin["calibration"],flush=True)
    cutoff=pin["calibration"]["cut"]
    spec=json.loads((paired/"paired.json").read_bytes())
    if spec["test"]!=pin["test"] or not spec["validation_only"]:
        raise ValueError("paired snapshot changed")
    proposals=paired/"paired.jsonl"
    rows=[json.loads(line) for line in proposals.read_bytes().splitlines()]
    pool={r['sha']:r for r in rows}
    if set(pool)!=held or len(rows)!=len(pool):
        raise ValueError("external coverage gap")
    results=dict(freeze=digest(out/"freeze.json"),test=pin["test"],branch=branch,detectors=spec["weights"],
                 proposals=digest(proposals),validation_only=True,countries={})
    aggregate=defaultdict(list)
    with (out/"evidence.jsonl").open("x") as log:
        for cc,records in truth.items():
            batches=[]
            for rec in records:
                row=pool[rec["sha"]]
                if row["cc"]!=cc:
                    raise ValueError("country changed")
                boxes=[h["box"] for h in row["hits"][branch]]
                if boxes:
                    batches.append((v/"holdout-all",rec["sha"]+".jpg",rec["sha"],boxes))
            gaps=iter(margin(evidence(encode(batches,encoder),params))) if batches else iter(())
            local=defaultdict(list)
            for rec in records:
                hits=pool[rec["sha"]]["hits"]
                trial=hits[branch]
                conf=[float(next(gaps)) for _ in trial]
                accepted=[h for h,g in zip(trial,conf) if g>=cutoff]
                for key,h in (("primary",hits["primary"]),("pilot",trial),("verified",accepted)):
                    local[key].append((rec["objects"],h))
                    if cc!="RO":
                        aggregate[key].append((rec["objects"],h))
                print(json.dumps(dict(sha=rec["sha"],country=cc,gaps=conf)),file=log)
            if next(gaps,None) is not None:
                raise ValueError("unmatched crop scores")
            results["countries"][cc]={k:score(r) for k,r in local.items()}
            print(cc,results["countries"][cc]["verified"]["iou50"],flush=True)
    results["countries"]["INT8"]={k:score(r) for k,r in aggregate.items()}
    (out/"verification.json").write_text(json.dumps(results,indent=2,allow_nan=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("root","v3","dataset","paired","out"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--frozen",type=Path)
    parser.add_argument("--branch",choices=["pilot_tiles","full960","full1152"],default="pilot_tiles")
    parser.add_argument("--wait-for")
    args=parser.parse_args()
    if args.wait_for:
        from tsr_rc4_chain import wait_for
        status=wait_for(args.paired.parent/"status.json",args.wait_for)
        if status["phase"]!="review_required" or digest(args.paired/"paired.json")!=status["hashes"]["external/paired.json"]:
            raise ValueError("missing verified paired replay")
    if args.out.name in ("",".",".."):
        raise ValueError("fresh output required")
    dest=local_root(args.out.parent)/args.out.name
    dest.mkdir()
    run(local_root(args.root),local_root(args.v3),local_root(args.dataset),local_root(args.paired),
        local_root(dest),local_root(args.frozen) if args.frozen else None,args.branch)
