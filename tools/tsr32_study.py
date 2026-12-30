"""Isolated, matched real vs mixed synthetic experiment using corrected training crops."""
import tsr_v3_train as t
from pathlib import Path
import json, numpy as np, cv2, subprocess, sys

def rows(f):
    return list(map(json.loads,Path(f).read_text().splitlines()))

def data():
    valid=[]
    for d in ("triangle","circle"):
        r,q,s=[rows(d+"/"+k+".jsonl") for k in ("result","qc","semantic")]
        assert len(r)==len(q)==len(s)
        for a,b,c in zip(r,q,s):
            assert a["output_sha"]==b["output_sha"]==c["output_sha"]
            if b["accepted"] and c["decision"]=="support" and b["qc3_class_id"]==(2 if d=="triangle" else int(a["code"]!="max_speed")):
                buf=Path(a["path"]).read_bytes()
                assert t.digest(buf)==a["output_sha"]
                im=t.crop(cv2.imdecode(np.frombuffer(buf,np.uint8),1),a["box"])
                valid.append((a,im))
        print(d,len(valid))
    return valid

def corrected(arr,tr):
    last=None
    for r in sorted(rows("geom/sources.jsonl"),key=lambda r:r["sha"]):
        i=r["index"]
        assert r["sha"]==tr[i]["sha"] and np.allclose(r["old_box"],tr[i]["box"])
        if last!=r["sha"]:
            buf=Path(r["path"]).read_bytes()
            assert t.digest(buf)==r["sha"]
            im=cv2.imdecode(np.frombuffer(buf,np.uint8),1)
            last=r["sha"]
        arr[i]=t.crop(im,r["box"])

if __name__=="__main__":
    t.train(sys.modules[__name__])
    subprocess.run([sys.executable,"-Bu","tsr_v3_eval.py","--v32"],check=True)
