"""Diagnostic only. Apply both country heads to identical pixels without changing QC."""
import json
from pathlib import Path
from collections import Counter
from tsr_gain_render import locked
from tsr_v3_semantic_qc import IndependentHead,crop,decide
from tsr33_run import rows

def run():
    samples=[r for r in rows("circle/result.jsonl") if r["code"] in ("Ban_TurnLeft","Ban_TurnRight")]
    old={r["output_sha"]:r for r in rows("circle/semantic.jsonl")}
    with locked():
        head=IndependentHead("cuda")
        out=[]
        for i in range(0,len(samples),16):
            items=samples[i:i+16]
            images=[crop(r) for r in items]
            scores={cc:head.predict(cc,images) for cc in ("AT","CZ")}
            for j,r in enumerate(items):
                v={cc:decide(r["code"],head.labels[cc],scores[cc][j]) for cc in scores}
                out.append(dict(idx=r["idx"],country=r["country"],code=r["code"],
                                previous=old[r["output_sha"]]["decision"],heads=v))
    Path("turn-check.json").write_text(json.dumps(out))
    for tag in ["conflict","support","uncertain"]:
        print(tag,Counter((r["country"],r["code"],r["heads"]["AT"]["pred"],r["heads"]["CZ"]["pred"]) for r in out if r["previous"]==tag))
if __name__=="__main__":run()
