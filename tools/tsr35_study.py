"""Only vary paint between arms. Keep the same no-entry labels and image keys."""
import sys,subprocess
from tsr33_study import corrected,t
from tsr33_run import rows
import numpy as np
import cv2

arms=("real","v34","v35")

def pool(d):
    rs,qs,ss=[rows(d+"/"+x+".jsonl") for x in ("result","qc","semantic")]
    assert len(rs)==len(qs)==len(ss)==43
    out={}
    for r,q,s in zip(rs,qs,ss):
        assert r["output_sha"]==q["output_sha"]==s["output_sha"] and r["code"]=="Ban_NoEntry"
        if q["accepted"] and q["qc3_class_id"]==1 and s["decision"]=="support":
            out[r["idx"]]=r
    return out

def data():
    old=pool("prior/noentry")
    new=pool("weather" if "--combined" in sys.argv else "split")
    paired=[]
    for key in sorted(old.keys()&new.keys()):
        a,b=old[key],new[key]
        assert all(a[k]==b[k] for k in ("box","sha","code","country"))
        assert all(a["noentry"][k]==b["noentry"][k] for k in ("center","axes","scale"))
        crops=[]
        for r in (a,b):
            buf=t.Path(r["path"]).read_bytes()
            assert t.digest(buf)==r["output_sha"]
            crops.append(t.crop(cv2.imdecode(np.frombuffer(buf,np.uint8),1),r["box"]))
        paired.append((b,np.stack(crops)))
    print("shared",len(paired),[x["idx"] for x,_ in paired])
    assert len(paired)==len(set(x["sha"] for x,_ in paired))>0
    return paired

if __name__=="__main__":
    t.K=1
    t.train(sys.modules[__name__])
    subprocess.run([sys.executable,"-Bu","tsr_v3_eval.py","--v32"],check=True)
