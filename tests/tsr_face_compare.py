"""Reconcile contextual decisions and a binary head using development data only."""
import argparse
from pathlib import Path
from collections import Counter
import json
import numpy as np
import sys

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_binary import load,predict,combine_face
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_v4 import grade
from tsr_v4_faces import evidence,KINDS
from fit_tsr_binary import DATA,TEST,stats


def levels(decisions,labels,probabilities,params):
    if set(labels)!={True,False} or len(labels)!=len(decisions) or len(probabilities)!=len(labels):
        raise ValueError("missing development data")
    positive=[p for d,y,p in zip(decisions,labels,probabilities) if d=="front" and y]
    negatives=[p for d,y,p in zip(decisions,labels,probabilities) if d=="review" and not y]
    if not positive or not negatives or not np.isfinite(probabilities).all():
        raise ValueError("cannot calibrate both directions")
    # Constrain the two changes separately. Do not veto a development true front or
    # promote a development negative. Leave an extra margin for ambiguous road cases.
    return dict(veto=max(0.,float(min(min(positive),params["low"]))-.01),
                rescue=float(max(max(negatives)+.01,params["high"])))


def freeze(root,out,params):
    policy=json.loads((root/"policy.json").read_bytes())
    manifest=Path((root/"candidate.txt").read_text().strip())
    if (manifest.parent.name!=digest(manifest) or digest(root/"policy.json")!=
            json.loads(manifest.read_bytes())["v4"]["policy"]["sha256"]):
        raise ValueError("parent policy changed")
    pins=json.loads(checked(root,"fit.json",DATA))["source_pins"]
    records=json.loads(checked(root,"real-training.json",pins["real-training.json"]))
    if digest(root/"real-features.npy")!=pins["real-features.npy"]:
        raise ValueError("input features changed")
    dev=np.array([r["split"]=="dev" for r in records])
    y=np.array([r["label"]=="front" for r in records])[dev]
    x=np.load(root/"real-features.npy",allow_pickle=False)[dev]
    base=[]
    logits=[]
    for key,data in [("faces.npz",x),("rear.npz",x[:,:768]/.65)]:
        if digest(root/key)!=policy["artifacts"][key]:
            raise ValueError("base changed")
        with np.load(root/key,allow_pickle=False) as model:
            logits.append(evidence(data,model))
    for z,rear in zip(*logits):
        a=np.sort(z)
        h=dict(face_kind=KINDS[int(z.argmax())],face_margin=float(z[0]-max(z[1:])),
               class_gap=float(a[-1]-a[-2]),rear_margin=float(rear[1]-rear[0]))
        base.append(grade(h,policy)["decision"])
    p=predict(x[:,:768],params)
    limits=levels(base,y,p,params)
    after=[combine_face(d,s,limits) for d,s in zip(base,p)]
    result=dict(base=manifest.parent.name,limits=limits,before=stats(y,np.array(base)=="front"),
                after=stats(y,np.array(after)=="front"),validation_only=True)
    with (out/"face-policy.json").open("x") as f:
        json.dump(result,f,indent=2)
    return limits


def replay(root,out,model,pin):
    params=load(model,pin)
    limits=freeze(root,out,params)
    prior=json.loads(checked(root,"challenge-result.json",TEST))
    if prior["release"]!=json.loads((out/"face-policy.json").read_bytes())["base"]:
        raise ValueError("contextual version drift")
    result=dict(model=pin,weak_labels=True,approved=[],limits=limits,results={})
    for cc in ("BR","TH"):
        group=[r for r in prior["rows"] if r["country"]==cc]
        y=np.array([r["weak"]=="front" for r in group])
        folder=root/cc
        refs=list(map(json.loads,(folder/"proposals.jsonl").read_bytes().splitlines()))
        ids={(r["sha"],tuple(r["box"])):r["id"] for r in refs if r["split"]=="holdout"}
        vectors=np.concatenate([np.load(f,allow_pickle=False) for f in sorted(folder.glob("vectors-*.npy"))])
        audit=json.loads((model.parent/"challenge.json").read_bytes())["results"][cc]
        if any(digest(folder/key)!=val for key,val in audit["features"].items()) or len(vectors)!=len(refs):
            raise ValueError("holdout features drift")
        p=predict(vectors[[ids[(r["sha"],tuple(r["box"]))] for r in group]],params)
        combined=np.array([combine_face(r["rc3"],z,limits) for r,z in zip(group,p)])=="front"
        result["results"][cc]=dict(before=audit["old"],local_only=audit["binary"],after=stats(y,combined),
            remaining=Counter(r["weak"] for r,t in zip(group,combined) if t))
    with (out/"face-report.json").open("x") as f:
        json.dump(result,f,indent=2)
    print(result)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for k in ("rc4","model","out"):
        cli.add_argument(k,type=Path)
    cli.add_argument("--pin",required=True)
    args=cli.parse_args()
    if args.out.name in ("",".",".."):
        raise ValueError("fresh output required")
    dir=local_root(args.out.parent)/args.out.name
    dir.mkdir()
    replay(local_root(args.rc4),local_root(dir),args.model,args.pin)
