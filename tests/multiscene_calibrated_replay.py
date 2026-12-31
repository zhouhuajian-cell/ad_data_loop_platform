"""Test a frozen class verifier on paired, previously held-out model predictions."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json
import hashlib
import sys
import numpy as np

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))

import fusion_calibration as fc
import perception_fusion as fusion
from fit_fusion_calibration import partition, validate, read, digest, CODES
from tsr_acceptance import metric
from tsr_rc3_local import local_root


def records(path):
    data=[json.loads(line) for line in path.read_bytes().splitlines()]
    rows={r["id"]:r for r in data}
    if len(rows)!=len(data):
        raise ValueError("duplicate detector rows")
    return rows


def compare(folder,source,file,pin,out):
    model=fc.load(file,pin)
    parts=[partition(folder,s) for s in ("fit","dev","test")]
    validate(parts)
    for k in ("fit","dev"):
        if digest(folder/k/"manifest.json")!=model["manifests"][k]:
            raise ValueError("changed calibration split")
    manifest=parts[-1]
    if digest(source/"frame_retrieval_review.json")!=manifest["pins"]["frame_retrieval_review.json"]:
        raise ValueError("test labels changed")
    test=read(source/"frame_retrieval_review.json")["splits"]
    original=read(source/"fusion-report.json")
    data={}
    for key in ("primary","ground","fast","visual"):
        path=source/(key+".jsonl")
        if digest(path)!=original["artifacts"][path.name]:
            raise ValueError("detector replay drift")
        data[key]=records(path)
    if len(manifest["rows"])!=232:
        raise ValueError("incomplete replay")
    summary=dict(model=pin,version=fusion.VERSION,approved=[],diagnostic_only=True,results={},
                 prior=digest(source/"fusion-report.json"),replay=digest(Path(__file__)))
    extra_visual={}
    if (out/"visual-extra.json").is_file():
        extra_visual=read(out/"visual-extra.json")
    required={}
    for mode in ("object","reference"):
        rows={k:[] for k in CODES}
        for frame in manifest["rows"]:
            key=frame["id"]
            a=frame["offset"]
            truth=test[frame["part"]]
            if truth["ids"][a]!=key or any(m[key]["sha"]!=frame["sha"] for m in data.values()):
                raise ValueError("test image identity mismatch")
            path=folder/"test"/(frame["sha"]+".npz")
            if digest(path)!=frame["feature"]:
                raise ValueError("changed visual feature")
            with np.load(path,allow_pickle=False) as f:
                x,t=f["global_vector"],f["local"].astype("f")
            def cached(tag):
                def predict(_,prompts):
                    if list(prompts.items())!=list(fusion.ROAD.items()):
                        raise ValueError("mismatched prompts")
                    return data[tag][key]["hits"]
                return predict
            verify=fc.Verifier(model,lambda im:(x,t))
            route=fusion.Fusion(cached("ground"),cached("fast"),verify)
            labels=list(fusion.ROAD)
            for name,label in CODES.items():
                positive,ignore=truth["truth"][name][:2]
                if a in ignore:
                    continue
                base=[r for r in data["primary"][key]["hits"] if r["label"]==label and r["score"]>=.35]
                kw={}
                if mode=="reference":
                    j=labels.index(label)
                    scores={tuple(r["box"]):r["scores"][j] for r in data["visual"][key]["hits"]}
                    base=[r for r in base if scores[tuple(r["box"])]>=.72]
                    def visual(_,boxes):
                        values=[]
                        for box in boxes:
                            k=tuple(box)
                            if k in scores:
                                values.append(scores[k])
                                continue
                            ident=frame["sha"]+"-"+",".join(map(str,box))
                            if ident in extra_visual:
                                values.append(extra_visual[ident][j])
                            else:
                                required[ident]=dict(id=key,sha=frame["sha"],box=box)
                                values.append(-1.)
                        return values
                    kw=dict(visual=visual,similarity=.72)
                im=SimpleNamespace(size=frame["size"])
                extra=route.review(im,[label],base,**kw)
                accepted=len(base)>len(route.conflicts)
                rows[name].append((a in positive,bool(base),bool(base or extra),bool(accepted or extra)))
        def counts(values,i):
            return metric(sum(t[0] and t[i] for t in values),sum(not t[0] and t[i] for t in values),
                          sum(t[0] and not t[i] for t in values))
        result={}
        for name,r in rows.items():
            rc1=original["results"][mode]["metrics"][name]
            before=counts(r,1)
            if before!=rc1["baseline"]:
                raise ValueError("replay baseline mismatch")
            after=counts(r,3)
            blockers=[]
            for tag,ref in (("primary",before),("rc1",rc1["with_review"])):
                for field in ("p","r"):
                    if after[field] is None or ref[field] is None:
                        blockers.append(tag+"."+field+".undefined")
                    elif after[field]<ref[field]:
                        blockers.append(tag+"."+field)
            if after["fp"]>before["fp"]:
                blockers.append("additional_false_positives")
            result[name]=dict(total=len(r),baseline=before,rc1=rc1["with_review"],
                              all_review=counts(r,2),verified=after,blockers=blockers)
        if mode!="reference" or not required:
            summary["results"][mode]=result
    if required:
        (out/"needed.json").write_text(json.dumps(required,sort_keys=True))
    summary.update(extra_visual_sha256=digest(out/"visual-extra.json") if extra_visual else None,
                   fusion_sha256=digest(Path(fusion.__file__)),missing_reference_crops=len(required),
                   unverified=["independent box annotations","negative Clip examples","end-to-end GPU business acceptance"])
    summary["complete"]=not required
    dest=out/("evaluation.json" if not required else "partial.json")
    with dest.open("x") as f:
        json.dump(summary,f,indent=2,allow_nan=False)
    print("additional reference crops",len(required))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("features","source","weights","out"):
        p.add_argument(k,type=Path)
    p.add_argument("--pin",required=True)
    a=p.parse_args()
    if a.out.name in ("",".","..") or a.out.is_symlink():
        raise ValueError("invalid output")
    out=local_root(a.out.parent)/a.out.name
    out.mkdir(exist_ok=True)
    compare(local_root(a.features),local_root(a.source),a.weights,a.pin,local_root(out))
