"""Offline artwork identification using an augmented, frozen national template bank.

An advisory guard for synthetic labels, not truth about the road or a sign's meaning.
No validation pixels or frame IDs are used to train or tune the bank.
"""
from pathlib import Path
import hashlib
import re
import json
import cv2
import numpy as np
import sys
from collections import Counter,defaultdict
from tsr_p0_scan import atomic,digest,read
from tsr_p1_batch import ROOT,load_forms
from tsr_p1_sources import JOB


def family(name):
    return re.sub(r"_v[0-9]+$","",Path(name).stem)


def features(bgr):
    tile=cv2.resize(bgr,(40,40),interpolation=cv2.INTER_AREA)
    features=[]
    for channel,weight in ((cv2.cvtColor(tile,cv2.COLOR_BGR2GRAY),.85),
                           (cv2.cvtColor(tile,cv2.COLOR_BGR2LAB)[:,:,1],.19),
                           (cv2.cvtColor(tile,cv2.COLOR_BGR2LAB)[:,:,2],.19)):
        small=cv2.resize(channel[4:36,4:36],(16,16),interpolation=cv2.INTER_AREA).astype(np.float32)
        z=small-small.mean()
        features.append(weight*z.ravel()/max(np.linalg.norm(z),110.))
    core=cv2.cvtColor(tile[7:33,7:33],cv2.COLOR_BGR2GRAY)
    z=cv2.resize(core,(14,14),interpolation=cv2.INTER_AREA).astype(np.float32)
    z-=z.mean()
    features.append(.65*z.ravel()/max(np.linalg.norm(z),120.))
    vec=np.concatenate(features)
    return vec/max(np.linalg.norm(vec),1.e-6)


def synth(art, rng, size, kind):
    h,w=art.shape[:2]
    dimension=64
    src=np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
    pad=rng.uniform(-1,4)
    dst=np.float32([[pad,pad],[63-pad,pad],[63-pad,63-pad],[pad,63-pad]])
    if kind!="base":
        dst+=rng.uniform(-3.2,3.2,(4,2)).astype(np.float32)
    if kind=="broken":
        # Controlled negatives only. No sampled original image is used here.
        art=art.copy()
        mid=h//2
        art[mid-h//9:mid+h//9,:,3]=0
    warped=cv2.warpPerspective(art,cv2.getPerspectiveTransform(src,dst),(dimension,dimension))
    a=warped[:,:,3:4].astype(np.float32)/255.
    bg=rng.uniform(50,175,(1,1,3)).astype(np.float32)
    pixels=warped[:,:,:3]*rng.uniform(.52,1.02)+rng.uniform(-15,30)
    image=(pixels*a+(1.-a)*bg).clip(0,255).astype(np.uint8)
    down=cv2.resize(image,(size,size),interpolation=cv2.INTER_AREA)
    down=cv2.GaussianBlur(down,(3,3),float(rng.uniform(.30,.95)))
    raw=cv2.imencode(".jpg",down,[cv2.IMWRITE_JPEG_QUALITY,95])[1]
    return cv2.imdecode(raw,cv2.IMREAD_COLOR)


def build(pools):
    """Fit shape-conditional nearest prototypes solely from the allowed RO asset catalog."""
    rng=np.random.RandomState(1120)
    bank={}
    validation=[]
    for shape,assets in pools.items():
        labels,prototypes=[],[]
        for m in assets:
            raw=Path(m["path"]).read_bytes()
            if digest(raw)!=m["sha256"]:
                raise ValueError("material drift")
            art=cv2.imdecode(np.frombuffer(raw,np.uint8),-1)
            y,x=np.where(art[:,:,3]>20)
            art=art[y.min():y.max()+1,x.min():x.max()+1]
            for i in range(28):
                labels.append(family(m["material"]))
                prototypes.append(features(synth(art,rng,(24,32,42,60,96)[i%5],"base" if i<4 else "train")))
            for i in range(8):
                validation.append((shape,family(m["material"]),synth(art,rng,(27,35,52,85)[i%4],"check")))
        bank[shape]=(labels,np.array(prototypes,dtype=np.float32))
    return bank,validation


def identify(bank,shape,im):
    labels,matrix=bank[shape]
    scores=(matrix@features(im)).reshape((-1,28))
    classes={}
    for i,row in enumerate(scores):
        val=float(np.partition(row,-3)[-3:].mean())
        name=labels[i*28]
        classes[name]=max(classes.get(name,-1.),val)
    top=sorted(classes.items(),key=lambda item:-item[1])
    return dict(label=top[0][0],score=round(top[0][1],5),margin=round(top[0][1]-top[1][1],5))


def evaluate(package,out):
    cv2.setNumThreads(1)
    pools,_=load_forms()
    bank,dev=build(pools)
    score=Counter()
    for shape,name,image in dev:
        score["n"]+=1
        score["correct"]+=identify(bank,shape,image)["label"]==name
    model={shape:dict(labels=names,sha=digest(vectors.tobytes())) for shape,(names,vectors) in bank.items()}
    model_id=digest(json.dumps(model,sort_keys=True).encode())
    atomic(out/"prototype.json",dict(model_id=model_id,synthetic=score,bank=model))
    np.savez_compressed(str(out/"prototype.npz"),**{k:v[1] for k,v in bank.items()})
    m=read(package/"manifest.json")
    if digest((package/"manifest.json").read_bytes())!=package.name:
        raise ValueError("unbound manifest")
    blocked=set(read("suppress-samples.json"))
    catalog={x["material"]:x for materials in pools.values() for x in materials}
    rows={}
    totals=Counter()
    for i,r in enumerate(m["frames"]):
        fid=r["frame_id"]
        if fid in blocked:
            raise ValueError("reserved")
        data=(package/(fid+".json")).read_bytes()
        jpeg=(package/(fid+".jpg")).read_bytes()
        if digest(data)!=r["json_sha256"] or digest(jpeg)!=r["image_sha256"]:
            raise ValueError("bad delivery")
        original=json.loads(data)["record"]
        image=cv2.imdecode(np.frombuffer(jpeg,np.uint8),1)
        if image is None:
            raise ValueError("unreadable delivery")
        claims=[]
        for o in original["objects"]:
            filename=o["material"]
            x,y,u,v=o["bbox"]
            pred=identify(bank,o["shape"],image[y:v,x:u])
            reasons=[]
            if filename not in catalog or catalog[filename]["sha256"]!=o["material_sha256"]:
                reasons.append("outside_current_catalog")
            elif pred["label"]!=family(filename):
                reasons.append("symbol_mismatch")
            elif pred["score"]<.54 or pred["margin"]<.025:
                reasons.append("uncertain_symbol")
            totals[reasons[0] if reasons else "corroborated"]+=1
            claims.append(dict(target_id=o["target_id"],expected=family(filename),prediction=pred,reasons=reasons))
        rows[fid]=dict(objects=claims,eligible=all(not c["reasons"] for c in claims),image_sha256=r["image_sha256"])
        if (i+1)%250==0: print(i+1,totals,flush=True)
    report=dict(sha256=model_id,reference=package.name,synthetic=score,totals=totals,rows=rows)
    atomic(out/"symbol.json",report)
    print("prototype",model_id,score,totals)


if __name__=="__main__":
    out=ROOT/"symbols"
    out.mkdir(exist_ok=True)
    package=ROOT/"release"/"packages"/read(ROOT/"release"/"receipt.json")["package_name"]
    evaluate(package,out)
