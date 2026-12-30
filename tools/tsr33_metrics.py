"""Summarize paired seeds at box and image level. No detector or threshold changes."""
import numpy as np
import json
from pathlib import Path

def score(a):
    sums=a.sum(axis=1)
    return np.stack((sums[:,0]/sums[:,1],sums[:,2]/sums[:,3]),axis=1)*100

def report(p):
    raw=np.load(p)
    assert len(raw["rc16-original"])=={"hold":400,"auxiliary":600}[p.stem]
    result={}
    for arm in ("original","real","v32"):
        keys=["rc16-original"] if arm=="original" else ["rc16-"+str(k)+"-"+arm for k in (4201,4202,4203)]
        a=np.stack([raw[k] for k in keys])
        assert (a[:,:,3]==raw["rc16-original"][:,3]).all()
        result["simulation" if arm=="v32" else arm]=dict(box=score(a).mean(0).tolist(),
              image=score(a>0).mean(0).tolist(),by_seed=score(a).tolist())
    pairs=np.stack([raw["rc16-"+str(k)+"-v32"]-raw["rc16-"+str(k)+"-real"] for k in (4201,4202,4203)])
    result["different_frame_counts"]=[int(x) for x in np.any(pairs,axis=2).sum(1)]
    return result

if __name__=="__main__":
    summary={}
    for name,path in (("v32","prev/full-study/mixed"),("circle","mixed"),("v33","full-study/mixed")):
        summary[name]={}
        for split in ("hold","auxiliary"):
            r=report(Path(path)/(split+".npz"))
            summary[name][split]=r
            print(name,split,np.round([r[a][k] for k in ("box","image") for a in ("real","simulation")],3).flatten(),r["different_frame_counts"])
    Path("summary.json").write_text(json.dumps(summary,indent=2))
