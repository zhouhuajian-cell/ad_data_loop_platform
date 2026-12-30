"""Matched real vs V3.3. Use a private sparse correction cache on local disk."""
import json,sys,subprocess
from pathlib import Path
import numpy as np
import tsr32_study as old
from tsr32_study import t

def data():
    valid=old.data()
    assert sum(r.get("shape")=="triangle" for r,_ in valid)==128
    assert len(valid)==205
    return valid

def corrected(arr,tr):
    with np.load("corrections.npz") as z:
        assert z["source"].item()==t.digest(Path("geom/sources.jsonl").read_bytes())
        assert z["train"].item()==t.digest((t.S/"sign/cache/train.json").read_bytes())
        arr[z["ids"]]=z["patches"]

if __name__=="__main__":
    t.cv2.setNumThreads(1)
    if "--prepare" in sys.argv:
        cache=t.S/"sign/cache"
        a=np.load(cache/"train.npy",mmap_mode="c")
        old.corrected(a,t.read(cache/"train.json"))
        ids=np.array([x["index"] for x in old.rows("geom/sources.jsonl")])
        assert len(set(ids))==len(ids)
        with open("corrections.npz","xb") as f:
            np.savez(f,ids=ids,patches=a[ids],source=t.digest(Path("geom/sources.jsonl").read_bytes()),
                     train=t.digest((cache/"train.json").read_bytes()))
        print(len(ids))
    else:
        t.train(sys.modules[__name__])
        subprocess.run([sys.executable,"-Bu","tsr_v3_eval.py","--v32"],check=True)
