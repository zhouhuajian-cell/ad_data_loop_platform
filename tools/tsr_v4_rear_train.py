"""Auxiliary backplate discrimination. Synthetic hardware is training augmentation only."""
from pathlib import Path
import json
import sys
import cv2
import numpy as np

from tsr_country import digest
from tsr_training_guard import training_lease
from tsr_v4_train import DINO,load_frames,read
from tsr_v4_faces import Encoder,crop
from tsr_v3_mine import free


def augment(bgr,box,rng):
    """Render unprinted metal panels, with a post, rails and optional bolts, on training backgrounds."""
    base=crop(bgr,box,.4)[:,:,::-1].copy()
    k=int(rng.integers(4))
    p=112
    rx=int(rng.integers(34,70)) if k==0 else int(rng.integers(54,71))
    ry=int(rng.integers(55,72))
    shade=int(rng.integers(40,202))
    def tone(z):
        return (int(np.clip(z,0,255)),)*3
    def outline(mat,a,b,val):
        if k==0:
            cv2.rectangle(mat,(p-a,p-b),(p+a,p+b),val,-1)
        elif k==1:
            cv2.fillConvexPoly(mat,np.array([[p,p-b],[p+a,p+b],[p-a,p+b]],np.int32),val)
        else:
            cv2.ellipse(mat,(p,p),(a,b),0,0,360,val,-1)
    rim=tone(shade+rng.choice([-1,1])*rng.integers(16,53))
    outline(base,rx,ry,rim)
    outline(base,rx-3,ry-3,tone(shade))
    rails=[[],[p],[p-ry//2,p+ry//2]][int(rng.integers(3))]
    for z in rails:
        width=int(rx*(.37 if k==1 else .82))
        cv2.rectangle(base,(p-width,z-2),(p+width,z+3),tone(shade-39),-1)
        cv2.line(base,(p-width,z-2),(p+width,z-2),tone(shade+46),2)
    x=p+int(rng.uniform(-.13,.13)*rx)
    u=int(rng.integers(3,11))
    col=shade+int(rng.choice([-1,1])*rng.uniform(20,108))
    y=int(p-ry*rng.uniform(.55,.98))
    cv2.rectangle(base,(x-u,y),(x+u,223),tone(col),-1)
    cv2.line(base,(x-u,y),(x-u,223),tone(col-40),2)
    cv2.line(base,(x+u-2,y),(x+u-2,223),tone(col+44),2)
    for z in rails:
        cv2.circle(base,(x,z),4,tone(shade+18),-1)
    angle=rng.uniform(-9,9)
    base=cv2.warpAffine(base,cv2.getRotationMatrix2D((p,p),angle,1),(224,224),
                        borderMode=cv2.BORDER_REPLICATE)
    tint=rng.uniform(-14,14,3)
    base=np.clip(base.astype('f')+tint+rng.normal(0,6,base.shape),0,255).astype('uint8')
    cut=base[max(0,p-int(ry*1.32)):min(224,p+int(ry*1.32)),
             max(0,p-int(rx*1.32)):min(224,p+int(rx*1.32))]
    size=int(rng.integers(14,115))
    cut=cv2.resize(cut,(size,size),interpolation=cv2.INTER_AREA)
    return cv2.resize(cut,(224,224),interpolation=cv2.INTER_CUBIC)[:,:,::-1].copy()


def collect(v):
    import torch
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(.22)
    encoder=Encoder(DINO,"cuda")
    rng=np.random.default_rng(79012)
    records=read("supervision.json")
    allowed={r["sha"] for r in records if r["subset"]=="train" and r["kind"]=="front"}
    vec=[];batch=[];keys=[]
    for key,bgr,boxes in load_frames(v,"train"):
        if key not in allowed or not boxes:
            continue
        batch.append(augment(bgr,boxes[int(rng.integers(len(boxes)))],rng))
        keys.append(key)
        if len(batch)==32:
            if free()<2500:
                raise RuntimeError("GPU headroom")
            vec.append(encoder.encode(batch))
            batch=[]
        if len(keys)==2048:
            break
    if batch:
        vec.append(encoder.encode(batch))
    np.save("metal.npy",np.concatenate(vec))
    Path("metal.json").write_text(json.dumps(keys))


def train():
    data=read("supervision.json")
    refs={(r["sha"],r["index"]):(r["kind"],r["subset"]) for r in data}
    train_rows=[];dev_rows=[];targets=[];dev_labels=[]
    for name in ("front","regions"):
        for (key,_,idx),z in zip(read(name+".json"),np.load(name+".npy")):
            if (key,idx) not in refs:
                continue
            kind,split=refs[key,idx]
            if split=="train":
                train_rows.append(z)
                targets.append(int(kind=="rear"))
            else:
                dev_rows.append(z)
                dev_labels.append(kind)
    training=np.load("metal.npy")
    x=np.column_stack([np.vstack([train_rows,training]),np.ones(len(train_rows)+len(training))])
    y=np.array(targets+[1]*len(training))
    weights=np.ones(len(y))
    weights[:len(targets)]+=15*np.asarray(targets)
    reg=np.eye(x.shape[1])*.8
    reg[-1,-1]=0
    coeff=np.linalg.solve((x.T*weights)@x+reg,(x.T*weights)@y).astype('f')
    scores=np.asarray(dev_rows)@coeff[:-1]+coeff[-1]
    floor=max(.5,float(np.quantile(scores[np.asarray(dev_labels)=="front"],.999)))
    np.savez("rear.npz",linear=coeff,floor=floor)
    val={}
    for k in sorted(set(dev_labels)):
        subset=scores[np.asarray(dev_labels)==k]
        val[k]=dict(count=len(subset),passed=int((subset>=floor).sum()))
    result=dict(training=len(y),synthetic=len(training),positive_real=int(sum(targets)),floor=floor,dev=val,
                provenance={p:digest(Path(p)) for p in ["metal.json","supervision.json","front.npy","regions.npy","metal.npy"]})
    print(result)
    Path("rear-fit.json").write_text(json.dumps(result,indent=2))


if __name__=="__main__":
    with training_lease():
        collect(Path(sys.argv[1]))
    train()
