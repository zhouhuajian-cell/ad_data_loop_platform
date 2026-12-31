"""Frozen diagnostic replay. Never turns weak visual labels into production approval."""
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import argparse
import os
import sys
import tempfile
import time
from collections import Counter

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
import perception_fusion as shared
from tsr_rc3_local import local_root
from tsr_acceptance import metric

NAMES=("cone","post","barrier","fence")
STREAMS=("primary","fast","ground","visual")
CUT=.72


def read(path):
    return json.loads(path.read_bytes())


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def records(path):
    data={}
    with path.open("rb") as f:
        for line in f:
            if not line.endswith(b"\n"):
                continue
            r=json.loads(line)
            if r["id"] in data:
                raise ValueError("repeated test index")
            data[r["id"]]=r
    return data


def measures(pairs):
    return metric(sum(t and p for t,p in pairs),sum(not t and p for t,p in pairs),sum(t and not p for t,p in pairs))


def evaluate(root):
    data={k:records(root/(k+".jsonl")) if (root/(k+".jsonl")).is_file() else {} for k in STREAMS}
    ids={k for d in read(root/"frame_recall_truth.json")["splits"].values() for k in d["ids"]}
    parts=read(root/"frame_retrieval_review.json")["splits"]
    expected={(p,k):i for p in ("query","boundary") for k,i in enumerate(parts[p]["ids"])}
    if set(expected.values()) & ids or len(expected)!=len(set(expected.values())):
        raise ValueError("training and evaluation indices overlap")
    pairs={}
    for mode in ("object","reference"):
        keys=STREAMS if mode=="reference" else STREAMS[:3]
        complete=set.intersection(*(set(data[k]) for k in keys))
        seen=set()
        bylabel={k:[] for k in NAMES}
        calls=Counter()
        for idx in sorted(complete):
            sample=data["primary"][idx]
            part,k=sample["part"],sample["offset"]
            if expected[part,k]!=idx or sample["sha"] in seen or any(
                    any(data[m][idx][attr]!=sample[attr] for attr in ("sha","size","part","offset")) for m in keys):
                raise ValueError("source drift or duplicate content")
            seen.add(sample["sha"])
            truth=parts[part]["truth"]
            image=SimpleNamespace(size=tuple(sample["size"]))
            def provider(name):
                def detect(_,prompts):
                    if list(prompts.items())!=list(shared.ROAD.items()):
                        raise ValueError("vocabulary mismatch")
                    return data[name][idx]["hits"]
                return detect
            route=shared.Fusion(provider("ground"),provider("fast"))
            for j,(name,key) in enumerate(zip(NAMES,shared.ROAD)):
                positives,ignore=truth[name][:2]
                if k in ignore:
                    continue
                base=[p for p in sample["hits"] if p["label"]==key and p["score"]>=.35]
                opts={}
                if mode=="reference":
                    look={tuple(h["box"]):h["scores"][j] for h in data["visual"][idx]["hits"]}
                    base=[p for p in base if look[tuple(p["box"])]>=CUT]
                    opts=dict(similarity=CUT,visual=lambda im,boxes:[look[tuple(b)] for b in boxes])
                extra=route.review(image,[key],base,**opts)
                bylabel[name].append((k in positives,bool(base),bool(base or extra)))
            calls.update(route.counts)
        result={}
        for name,rows in bylabel.items():
            before,after=[measures([(r[0],r[i]) for r in rows]) for i in (1,2)]
            result[name]=dict(total=len(rows),positive=sum(r[0] for r in rows),baseline=before,
                              with_review=after,regressions=[k for k in "pr" if before[k] is None
                              or after[k] is None or after[k]<before[k]])
        pairs[mode]=dict(frames=len(complete),metrics=result,calls=calls)
    return dict(version=shared.VERSION,code=fingerprint(Path(shared.__file__)),expected=len(expected),
                reviewed_reference_minimum=CUT,complete=all(r["frames"]==len(expected) for r in pairs.values()),
                diagnostic_only=True,approved=[],results=pairs,artifacts={
                  f.name:fingerprint(f) for f in [root/"frame_retrieval_review.json",root/"frame_recall_truth.json",
                                                 *(root/(k+".jsonl") for k in STREAMS)] if f.is_file()},
                missing=["independent human boxes","independent complete Clip positives and negatives",
                         "GPU business replay","per-domain distilled and TensorRT parity"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    args=parser.parse_args()
    root=local_root(Path.cwd())
    while True:
        report=evaluate(root)
        with tempfile.NamedTemporaryFile(mode="w",dir=root,delete=False) as f:
            json.dump(report,f,indent=2,allow_nan=False)
        Path(f.name).replace(root/"fusion-report.json")
        print({k:r["frames"] for k,r in report["results"].items()},flush=True)
        if report["complete"] or not args.watch:
            break
        import subprocess
        if not any(subprocess.check_output(["systemctl","show","mf-"+k,"-p","ActiveState","--value"],
                    text=True,timeout=10).strip()=="active" for k in STREAMS):
            raise SystemExit("incomplete source streams")
        time.sleep(30)
