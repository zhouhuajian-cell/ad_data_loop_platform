"""Isolated after-RC5 binary verification. The production and RC6 queues are never altered."""
from pathlib import Path
import argparse
import os
import sys
import time
import json

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_rc5_detector import write
from tsr_rc3_local import local_root
from tsr_rc4_summary import compare
from tsr_rc5_eval import baseline
from tsr_rc5_chain import active
from tsr_rc67_chain import ready
from tsr_country import digest
import tsr_checkpoint_replay
import tsr_binary_replay

HEAD="b2c62b7dba80fdc4a901b0a3b31c1ad0739d7ff6ace85e6fcda4feb389cfdce7"


def run(v,w,q,model,out,unit):
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise RuntimeError("CPU only")
    queue=digest(q/"queue.json")
    code={str(p):digest(p) for p in Path(__file__).resolve().parent.glob("*.py")}
    status=dict(version="face-final-1",approved=[],queue=queue,head=HEAD,validation_only=True)
    def stage(state,**extra):
        write(out/"status.json",dict(status,stage=state,updated=time.time(),**extra))
    try:
        if digest(model/"face.npz")!=HEAD:
            raise ValueError("wrong binary model")
        stage("waiting_rc5")
        while active(unit):
            time.sleep(60)
        status["detector"]=ready(q)
        if digest(q/"queue.json")!=queue or any(digest(p)!=sha for p,sha in code.items()):
            raise ValueError("snapshot changed")
        stage("full_replay")
        raw=out/"raw"
        raw.mkdir()
        tsr_checkpoint_replay.run(v,w,q,None,raw,True)
        stage("face_replay")
        rerun=out/"binary"
        rerun.mkdir()
        tsr_binary_replay.replay(v,raw,model,HEAD,rerun,full=True)
        result=json.loads((rerun/"report.json").read_bytes())
        old,four=baseline(w)
        five=json.loads((q/"external/report.json").read_bytes())
        if result["checkpoint"]!=status["detector"]:
            raise ValueError("detector drift")
        issues={}
        for cc,row in result["countries"].items():
            refs={k:old["countries"][cc][k] for k in ("production","v3","v3_rc2","auto_front")}
            refs.update(rc4=four["countries"][cc]["full1152"],rc5=five["countries"][cc]["high"],
                        cpu=row["primary"])
            issues[cc]=compare(row["binary"],refs)[1]
        stage("review_required",blockers=issues,report=digest(rerun/"report.json"))
    except Exception as e:
        stage("failed",error=str(e)[:512])
        raise


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v3","rc4","rc5","model","output"):
        p.add_argument(k,type=Path)
    p.add_argument("--unit",required=True)
    a=p.parse_args()
    if a.output.name in ("",".","..") or not a.unit.replace("-","").isalnum():
        raise ValueError("invalid job")
    root=local_root(a.output.parent)/a.output.name
    root.mkdir()
    run(local_root(a.v3),local_root(a.rc4),local_root(a.rc5),local_root(a.model),local_root(root),a.unit)
