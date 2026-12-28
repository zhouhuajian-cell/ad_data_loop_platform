"""Fit local and surrounding RC10 sign verifiers on the isolated CPU worker."""
import json
import sys
from collections import Counter
import numpy as np
from tsr_rc10_scope import HOME,B,W,VERSION,checked,digest,held,local,require,encode,new_dir
from tsr_rc10_data import selection,SELECTION
from tsr_rc8_face import train_head,predict,operating,checked_heads
from tsr_rc8_features import encoder
from tsr_v4_faces import crop

OLD="8a04edc77a1ae6cce15d27e5704c5ff9aea903382ab6b49e1c19b9bb96518899"
WIDE="484afdf2a1ec420c794e1033f6689cc23ea25e614c4a7ed923566a6e250d986b"


def pair(r):
    return r["sha"],tuple(r["box"])


def array(path,pin):
    require(digest(path)==pin,"stale features")
    return np.load(path,allow_pickle=False)


def score(z,rows,cut):
    bad=Counter(r["label"] for r,s in zip(rows,z) if (s>=cut)!=(r["label"]=="front"))
    tp=sum(r["label"]=="front" for r in rows)-bad["front"]
    return dict(errors=bad,p=tp/max(1,tp+sum(bad.values())-bad["front"]),r=tp/max(1,tp+bad["front"]))


def fit(out):
    import cv2
    import torch
    require(not torch.cuda.is_available(),"CPU isolation")
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    old=checked_heads(B/"face1",OLD)
    meta=json.loads(checked(B/"face1","frozen.json",OLD))
    wide=json.loads(checked(B/"wide2","ready.json",WIDE))
    base=list(map(json.loads,checked(B/"wide2","sources.jsonl",wide["sources"]).splitlines()))
    context=array(B/"wide2/context.npy",wide["features"])
    hist=array(W/"real-features.npy",meta["legacy_features"])[:,:768]
    def archive(name):
        root=B/name
        info=json.loads(checked(root,"complete.json",meta["archives"][name]))
        rows=list(map(json.loads,checked(root,"regions.jsonl",info["ledger"]).splitlines()))
        vec=array(root/"features.npy",info["features"])
        require(len(rows)==len(vec),"archive mismatch")
        return rows,vec
    chips,chipvec=archive("chipfeat1")
    extra,xml=archive("xmlfeat1")
    lut={pair(r):x for r,x in zip(chips,chipvec)}
    train,dev=base[:7663],base[7663:]
    require(len(dev)==387 and len(context)==len(base),"dev alignment")
    def vector(r):
        return hist[r["feature_row"]] if "feature_row" in r else lut[pair(r)]
    known={pair(r) for r in base}
    additional=[]
    for r in selection():
        if r["kind"]=="candidate" and pair(r) not in known:
            known.add(pair(r))
            additional.append(dict(r,label=r["decision"],group=r["source"]))
    blocked=held()|{r["sha"] for r in dev}
    pool=train+additional+extra
    require(not {r["sha"] for r in pool}&blocked and
            not {r["group"] for r in pool}&{r["group"] for r in dev},"dev leak")
    print("new labels",Counter(r["label"] for r in additional),flush=True)
    net=encoder("cpu")
    surround=[]
    face=[]
    for start in range(0,len(additional),12):
        batch=[]
        for r in additional[start:start+12]:
            raw=checked(B,B/r["path"],r["sha"])
            im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
            batch.extend([crop(im,r["box"]),crop(im,r["box"],.80)])
        z=net.encode(batch)
        face.extend(z[::2])
        surround.extend(z[1::2])
    result=dict(version=VERSION,backbone=meta["backbone"],prior=OLD,context=WIDE,selection=SELECTION,
                validation_only=True,approved=[],dev=Counter(r["label"] for r in dev),
                train=Counter(r["label"] for r in pool),new=Counter(r["label"] for r in additional))
    for name,x,rows,dx,prior in (
        ("face",np.concatenate(([vector(r) for r in train],face,xml)),pool,np.stack([vector(r) for r in dev]),old),
        ("surround",np.concatenate((context[:len(train)],surround)),train+additional,context[len(train):],old["surround"])):
        baseline=score(predict(dx,prior),dev,float(prior["cut"]))
        trials={}
        for size in (0,64):
            params=train_head(x,rows,size)
            z=predict(dx,params)
            limits,metrics=operating(z,dev)
            s=score(z,dev,limits["cut"])
            key=name+str(size)
            file=out/(key+".npz")
            np.savez(file,**params,**limits)
            trials[key]=dict(scores=metrics,sha=digest(file),dev=s,thresholds=limits,
                             eligible=all(s[k]>=baseline[k] for k in ("p","r")))
        choice=max(trials,key=lambda k:(trials[k]["eligible"],min(trials[k]["dev"][i] for i in ("p","r"))))
        print(name,baseline,choice,trials[choice]["dev"],flush=True)
        if name=="face":
            result.update(choice=choice,trials=trials,baseline=baseline)
        else:
            (out/"surround.npz").write_bytes(checked(out,choice+".npz",trials[choice]["sha"]))
            result["surround"]=dict(model=trials[choice]["sha"],margin=.8,choice=choice,trials=trials,baseline=baseline)
    (out/"frozen.json").write_bytes(encode(result))
    checked_heads(out,digest(out/"frozen.json"))


if __name__=="__main__":
    local()
    fit(new_dir(HOME/sys.argv[1]))
