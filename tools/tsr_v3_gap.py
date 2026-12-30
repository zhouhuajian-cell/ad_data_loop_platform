"""Offline real/sim discrepancy test. Hold one country out and match target class before fitting."""
import os,json
from pathlib import Path
from collections import defaultdict,Counter
import cv2,numpy as np
from scipy.stats import rankdata
from tsr_gain_render import S,read,locked
NAMES=("V2","V3 weather","V3 rim")
def rows(p):
    return [json.loads(x) for x in Path(p).open()]
def patch(path,box):
    from rc12_signnet import crop
    return crop(cv2.imread(path),box)
def camera(im):
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype("f")
    y,x=np.mgrid[:64,:64]
    m=(x-31.5)**2+(y-31.5)**2<26**2
    lap=cv2.Laplacian(g,cv2.CV_32F)
    red=im[:,:,2].astype("f")-im[:,:,0].astype("f")
    high=g-cv2.GaussianBlur(g,(3,3),.9)
    dx=cv2.Sobel(g,cv2.CV_32F,1,0)
    dy=cv2.Sobel(g,cv2.CV_32F,0,1)
    edge=cv2.magnitude(dx,dy)
    quiet=m&(edge<=np.percentile(edge[m],40))
    return np.array([g[m].mean(),np.percentile(red[m],85),np.std(lap[m]),np.median(abs(high[quiet]))])
def embed(engine,imgs):
    import torch
    import torch.nn.functional as F
    def one(images):
        x=torch.from_numpy(images).cuda().float().flip(3)/255
        x=F.interpolate(((x-engine._dino_mean)/engine._dino_std).permute(0,3,1,2),(224,224),mode="bicubic",align_corners=False)
        with torch.autocast("cuda",dtype=torch.float16):
            z=engine._dino_s(pixel_values=x).last_hidden_state.float()
        return F.normalize(torch.cat([F.normalize(z[:,0],dim=1),F.normalize(z[:,1:].mean(1),dim=1)],dim=1),dim=1).cpu().numpy()
    return np.concatenate([one(imgs[i:i+48]) for i in range(0,len(imgs),48)])
def audit(v32=False):
    import sys
    sys.path.insert(0,str(S/"sign/code"))
    base=Path("../tsr-v3-20261230") if v32 else Path(".")
    updated={x["sha"]:x for x in rows("circle/result.jsonl")} if v32 else {}
    runs=[rows(base/x) for x in ["v2.jsonl","result.jsonl","rim/result.jsonl"]]
    assert all(len(d)==278 for d in runs)
    reference=read(S/"sign/cache/train.json")
    real=np.load(S/"sign/cache/train.npy",mmap_mode="r")
    blocked={x["sha"] for x in runs[0]}
    by=defaultdict(list)
    for i,t in enumerate(reference):
        if t["country"] not in ("AT","CZ") or "2M" not in t["group"] or "8M" in t["group"] or t["sha"] in blocked:continue
        x,y,u,v=t["box"];s=min(u-x,v-y)
        if s>=40 and .84<=(u-x)/(v-y)<=1.2:by[t["country"],t["code"],t["number"]].append((i,s,t["sha"]))
    pairs=[];used=set();metrics=[];all_images=[]
    for i,triplet in enumerate(zip(*runs)):
        r=triplet[0]
        assert all(v["sha"]==r["sha"] and v["code"]==r["code"] and v["box"]==r["box"] for v in triplet)
        if v32:
            if r["sha"] not in updated:
                all_images.append(None)
            else:
                triplet=(triplet[0],triplet[2],updated[r["sha"]])
                assert triplet[2]["code"]==r["code"] and triplet[2]["box"]==r["box"]
        a=patch(r["original"],r["box"])
        imgs=[patch(v["path"],v["box"])for v in triplet]
        metrics.append([camera(img)-camera(a) for img in imgs])
        if len(all_images)==i:all_images.append([a,*imgs])
        x,y,u,v=r["box"];size=min(u-x,v-y)
        key=(r["country"],r["code"],r["number"])
        opts=[(abs(np.log(s/size)),j,sha) for j,s,sha in by[key] if sha not in used]
        if not opts:continue
        gap,j,sha=min(opts)
        if gap>np.log(1.35):continue
        used.add(sha)
        pairs.append((i,r["country"],j))
    if v32:
        indices=[j for j,x in enumerate(all_images) if x is not None]
        pairs=[(indices.index(i),cc,j) for i,cc,j in pairs if i in indices]
        metrics=[metrics[j] for j in indices]
        all_images=[all_images[j] for j in indices]
        assert len(indices)==len(updated)
    print("pairs",Counter(p[1] for p in pairs),flush=True)
    import torch
    from tsr_sem_rc16 import RC16SemanticEngine
    with locked(),torch.inference_mode():
        engine=RC16SemanticEngine()
        bank=embed(engine,np.array(all_images).reshape(-1,64,64,3)).reshape(len(all_images),4,-1)
        genuine=embed(engine,real[[p[2] for p in pairs]])
    X=bank[[p[0] for p in pairs],1:]
    cc=np.array([p[1] for p in pairs])
    report={}
    for i,name in enumerate(("V2","V3.1","V3.2") if v32 else NAMES):
        sims=X[:,i]
        result=dict(appearance_mae=np.abs(np.array(metrics)[:,i,:]).mean(0).tolist())
        for country in ("AT","CZ"):
            test=cc==country
            tr=np.vstack([genuine[~test],sims[~test]]).astype("d")
            train_y=np.repeat([-1,1],sum(~test))
            center=tr.mean(0);tr-=center
            w=tr.T@np.linalg.solve(tr@tr.T+.1*np.eye(len(tr)),train_y)
            scores=(np.vstack([genuine[test],sims[test]])-center)@w
            n=int(sum(test))
            auc=(rankdata(scores)[n:].sum()-n*(n+1)/2)/(n*n)
            result[country]=dict(n=n,auc=float(auc),gap=abs(auc-.5))
        report[name]=result
        print(name,result)
    Path("gap.json").write_text(json.dumps(report,indent=2))
if __name__=="__main__":
    import sys
    cv2.setNumThreads(1);audit("--v32" in sys.argv)
