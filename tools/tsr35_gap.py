"""Frozen country holdouts. Measure all matched signs and no-entry alone, before filtering."""
from tsr_v3_gap import S,read,rows,patch,embed,locked
from pathlib import Path
import numpy as np,cv2,sys,json
from collections import defaultdict,Counter
from tsr32_domain import interval
sys.path.insert(0,str(S/"sign/code"))

def pairs():
    sources=rows("../tsr-v3-20261230/v2.jsonl")
    prev={r["sha"]:r for r in rows("circle/result.jsonl")}
    versions=[{r["sha"]:r for r in rows(d+"/result.jsonl")} for d in ("prior/noentry","noentry","weather","split")]
    assert len(versions[0])==43 and all(v.keys()==versions[0].keys() for v in versions)
    ref=read(S/"sign/cache/train.json")
    blocked={r["sha"] for r in sources}
    by=defaultdict(list)
    for i,r in enumerate(ref):
        if r["country"] not in ("AT","CZ") or "2M" not in r["group"] or "8M" in r["group"] or r["sha"] in blocked:continue
        x,y,u,v=r["box"]
        if min(u-x,v-y)>=40 and .84<=(u-x)/(v-y)<=1.2:
            by[r["country"],r["code"],r["number"]].append((i,min(u-x,v-y),r["sha"]))
    used=set()
    result=[]
    for r in sources:
        x,y,u,v=r["box"];size=min(u-x,v-y)
        opts=[(abs(np.log(s/size)),j,key) for j,s,key in by[r["country"],r["code"],r["number"]] if key not in used]
        if not opts:continue
        gap,j,key=min(opts)
        if gap>np.log(1.35):continue
        used.add(key)
        if r["sha"] not in prev:continue
        first=prev[r["sha"]]
        active=r["sha"] in versions[0]
        samples=[first]+[v.get(r["sha"],first) for v in versions]
        assert all(a["code"]==r["code"] and a["box"]==r["box"] for a in samples)
        result.append(dict(country=r["country"],group=first["group"],real_group=ref[j]["group"],active=active,
                           idx=first["idx"],paths=[a["path"] for a in samples],box=r["box"],ref=j))
    assert len(result)==179
    return result

def prepare():
    p=pairs()
    real=np.load(S/"sign/cache/train.npy",mmap_mode="r")
    bank=[];used={};order=[]
    for r in p:
        bank.append(real[r["ref"]]);ids=[len(bank)-1]
        for path in r["paths"]:
            if path not in used:
                used[path]=len(bank)
                bank.append(patch(path,r["box"]))
            ids.append(used[path])
        order.append(ids)
    np.savez("domain-data.npz",bank=np.stack(bank),order=np.array(order))
    Path("pairs.json").write_text(json.dumps(p))
    print(Counter((r["country"],r["active"]) for r in p))

def evaluate():
    import torch
    from tsr_sem_rc16 import RC16SemanticEngine
    p=read(Path("pairs.json"))
    data=np.load("domain-data.npz")
    with locked(),torch.inference_mode():
        vec=embed(RC16SemanticEngine(),data["bank"])[data["order"]].astype(float)
    report={}
    for subset in ("overall","noentry"):
        sel=np.array([subset=="overall" or r["active"] for r in p])
        for cc in ("AT","CZ"):
            test=np.array([r["country"]==cc for r in p])
            held=[r for i,r in enumerate(p) if test[i] and sel[i]]
            result=dict(n=len(held),groups=len({r["group"] for r in held}),reference_groups=len({r["real_group"] for r in held}))
            for i,label in enumerate(("v33","v34","luma","combined","split"),1):
                z=vec[sel&~test][:,[0,i],:].reshape(-1,vec.shape[2])
                mean=z.mean(0); z-=mean
                w=z.T@np.linalg.solve(z@z.T+.1*np.eye(len(z)),np.tile([-1.,1.],len(z)//2))
                scores=(vec[sel&test][:,[0,i],:]-mean)@w
                result[label]=interval(scores[:,0],scores[:,1],held)
            report[subset+"_"+cc]=result
            print(subset,cc,len(held),[round(result[k]["auc"],4) for k in ("v33","v34","luma","combined","split")])
    Path("gap35.json").write_text(json.dumps(report,indent=2))

if __name__=="__main__":
    cv2.setNumThreads(1)
    if "--prepare" in sys.argv:prepare()
    else:evaluate()
