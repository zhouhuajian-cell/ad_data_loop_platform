"""Gate production overlays against frozen metrics and a real mixed-sign job."""
import hashlib
import json
import shutil
import sys
from pathlib import Path
import types
from rc10_frame import isolate
isolate()
import run_fine35_rc16 as runner
import frame_delivery, frame_results
import fine35

load=lambda p:json.loads(p.read_bytes())
def pct(x):
    return [round(100*x["tp_pred"]/x["pred"],2),round(100*x["tp_gt"]/x["gt"],2)]

report={}
for split in ("site","cal","extended","hold","auxiliary","disjoint"):
    if split=="disjoint":
        d=load(Path("gpu-disjoint.json"))
    else:
        d=load(Path(split+"-pr.json"))["data"]
    for mode in ("lite","full"):
        a,b=(d[mode+k] for k in (("-proposed","-code") if split=="disjoint" else ("-old","-0.65")))
        for band in ("all","combined"):
            x,y=a[band],b[band]
            assert x["DETECT"]==y["DETECT"]
            assert all(x[k]["pred"]>=y[k]["pred"] for k in x if k!="Other")
            assert sum(x[k]["pred"] for k in ("BUSINESS","Other"))==sum(y[k]["pred"] for k in ("BUSINESS","Other"))
            p,r=pct(x["BUSINESS"]); q,s=pct(y["BUSINESS"])
            assert q>=p and s>0
            report[split,mode,band]=[p,r,q,s]
            if split=="hold":
                check=load(Path("gpu-hold.json"))
                assert check[mode+"-code"][band]["BUSINESS"]==y["BUSINESS"]
                assert check[mode+"-proposed"][band]["BUSINESS"]==x["BUSINESS"]
print("all paired checks passed",flush=True)
src=Path(sys.argv[1])
dest=Path.cwd()/"preview"/src.name
dest.mkdir(parents=True,exist_ok=True)
for name in ("rows.json","config.json","approved.json","status.json"):
    shutil.copy2(src/name,dest/name)
assert load(dest/"approved.json")==[]
cfg=load(dest/"config.json")
summary=runner.run_job(dest,load(dest/"rows.json"),cfg["tsr_route"]["sha256"])
assert summary["version"]=="rc16sem-lite-v2" and summary["frames"]==6 and summary["boxes"]==12
print(summary)
screen=types.SimpleNamespace(ROOT=dest.parent,status=lambda d:load(d/"status.json"),load=load,
                             frame_tags=types.SimpleNamespace(decorate=lambda *args:None))
mock=types.ModuleType("perception_feedback")
mock.decisions=lambda *a,**k:[]
sys.modules["perception_feedback"]=mock
for label,n in [("",6),("Other",6),("E_SIGN_ALL_RESTRICTIONS_END",6),("Warning_ConstructionSign",0)]:
    state=frame_results.detail(screen,dest,1,label,"score_desc")
    selected=frame_delivery.candidates(screen,dest,cfg,label)
    print(label,n,state["filtered"],len(selected),flush=True)
    assert state["filtered"]==n==len(selected)
    assert state["label_counts"]["Other"]==6
    for row in state["rows"]:
        top,low=sorted(row["hits"],key=lambda h:h["box"][1])
        assert top["label"]=="Other" and low["label"]=="E_SIGN_ALL_RESTRICTIONS_END"
print("PASS mixed-sign review and selection")
