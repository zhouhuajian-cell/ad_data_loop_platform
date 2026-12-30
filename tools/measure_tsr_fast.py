"""Measure the production B2 replay against the archived RC10M detector on original hold frames."""
import json
from pathlib import Path
from collections import Counter
from rc18_add_replay import stats,summary,iou

def read(path):
    return Path(path).read_bytes()

def evaluate():
    root=Path("/data/models/tsr_sign_global/runs/rc15-20261229")
    gold={x["sha"]:x for x in json.loads(read(root/"locked/hold.json"))}
    base={x["sha"]:x for x in json.loads(read(root/"cache/hold/index.json"))}
    run=json.loads(read("hold.json"))
    actual={pred["sha"]:pred for batch in run["batches"] for pred in batch["predictions"]}
    assert len(actual)==400 and set(gold)==set(base)==set(actual)
    changed=[]
    raw=[Counter(),Counter()]
    totals=[0,0]
    delta=[]
    unmatched=[]
    for sha,pred in actual.items():
        truth=gold[sha]
        labels=dict(front=[g[0] for g in truth["gt"]], ignore=truth["ignore"])
        old=base[sha]["M"]
        new=[(h["box"],h["score"]) for h in pred["hits"]]
        for i,pairs in enumerate([old,new]):
            raw[i].update(stats(labels,pairs))
            totals[i]+=len(pairs)
        if sorted(b for b,q in old)!=sorted(b for b,q in new):
            changed.append(sha)
            pool=list(new)
            for b,q in old:
                ov,j=max(((iou(b,c),idx) for idx,(c,score) in enumerate(pool)), default=(0,-1))
                if ov<.5:
                    unmatched.append("lost")
                    continue
                c,score=pool.pop(j)
                delta.append(max(abs(a-d) for a,d in zip(b,c)))
            unmatched.extend(["added"]*len(pool))
    out=dict(original=summary(raw[0]),b2=summary(raw[1]),frames=len(actual),boxes=totals,
             changed_frames=len(changed),max_coord_delta=max(delta,default=0),
             unmatched=dict(Counter(unmatched)),stats=run["stats"],
             inference_s=sum(v["elapsed"] for v in run["batches"]),
             read_s=sum(v["io"] for v in run["batches"]),startup_s=run["startup"])
    Path("hold-diff.json").write_text(json.dumps(changed))
    print(json.dumps(out,indent=2))

if __name__=="__main__":evaluate()
