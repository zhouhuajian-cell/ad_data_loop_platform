"""Paired GPU replay against retained manifests, outside the active Clip/task stores."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import bump_stream
import perception_bump
import perception_pipeline as core
from perception_validation import read_json,digest,metrics


def validate_training(rows,head):
    membership=[[r[k] for k in ("key","group","box","truth")] for r in rows]
    if (len({r["key"] for r in rows})!=len(rows) or len(rows)!=head["samples"] or
            hashlib.sha256(json.dumps(membership).encode()).hexdigest()!=head["training_sha256"]):
        raise ValueError("training inventory changed")


def compare(items,baseline,truth):
    if (len(items)!=len(baseline) or len(truth)!=len(items) or
            [r["key"] for r in items]!=[r["key"] for r in baseline] or
            {r["key"] for r in items}!=set(truth)):
        raise ValueError("replay alignment error")
    def score(rows):
        counts=Counter((truth[r["key"]],bool(r["hits"])) for r in rows)
        return metrics([counts[1,True],counts[0,True],counts[1,False],counts[0,False]])
    changed=[a["key"] for a,b in zip(items,baseline) if a["hits"]!=b["hits"]]
    return dict(reference=score(baseline),observed=score(items),changed=changed,
                samples=len(items),output_sha256=digest(items))


def replay(rows):
    from PIL import Image
    result=[]
    for i in range(0,len(rows),6):
        batch=rows[i:i+6]
        images,metadata=[],[]
        for row in batch:
            path=row["path"]
            if "/.ad-ref" in path:
                image,meta=bump_stream.read(path,None,(384,384,3))
                key=bump_stream.delivery_digest(image)
                if not hasattr(image,"_bump_route"):
                    raise ValueError("missing router")
            else:
                import io
                data=Path(path).read_bytes()
                key=hashlib.sha256(data).hexdigest()
                image=Image.open(io.BytesIO(data)).convert("RGB")
                meta=dict(path=path)
            if key!=row["key"]:
                raise ValueError("source frame changed")
            images.append(image)
            metadata.append(meta)
        hits=perception_bump.detect(images,metadata)
        if len(hits)!=len(batch):
            raise ValueError("missing frame results")
        result.extend(dict(key=row["key"],hits=hit) for row,hit in zip(batch,hits))
        if i%60==0:
            print(len(result),"/",len(rows),flush=True)
    return json.loads(json.dumps(result,allow_nan=False))


def run(archive,output):
    from check_perception_release import verify
    import cv2
    import torch
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    build=verify(require_models=True,probe=True)["build"]
    output.mkdir(mode=0o700,exist_ok=False)
    train=read_json(archive/"train.json")
    model_path=Path(core.checked_path("bump_head"))
    validate_training(train,read_json(model_path))
    lookup={r["key"]:r for r in train}
    groups={r["group"] for r in train}
    previous=archive/"candidate"
    binding=read_json(previous/"binding.json")
    report=dict(build=build,reference_build=binding["release"]["build"],suites={},diagnostic_only=True)
    for name in ("external","74","97","210"):
        path=previous/(name+".json")
        reference=read_json(path)
        if name=="external":
            rows=read_json(archive/"holdout.json")
            if any(r["group"] in groups or r["key"] in lookup for r in rows):
                raise ValueError("external sample leakage")
        else:
            if len(reference)!=int(name) or hashlib.sha256(path.read_bytes()).hexdigest()!=binding["files"][name]:
                raise ValueError("baseline changed")
            rows=[lookup[r["key"]] for r in reference]
        observed=replay(rows)
        result=compare(observed,reference,{r["key"]:r["truth"] for r in rows})
        report["suites"][name]=result
        print(name,result["observed"],len(result["changed"]),flush=True)
        (output/path.name).write_text(json.dumps(observed),encoding="utf-8")
    report["parity"]=not any(r["changed"] for r in report["suites"].values())
    (output/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    raise SystemExit(0 if run(args.archive,args.output)["parity"] else 1)

