"""Fit on the labelled training partition and calibrate only on the disjoint development partition."""
from pathlib import Path
import hashlib
import json
import argparse
import numpy as np
import fusion_calibration as fc
from tsr_rc3_local import local_root

# Only taxonomy aliases are dataset-specific. Other vocabularies may supply their own mapping.
CODES={"cone":"traffic cone","post":"bollard","barrier":"water filled road barrier",
       "fence":"construction barricade"}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def partition(folder,name):
    part=read(folder/name/"manifest.json")
    for r in part["rows"]:
        if not r["part"] in {"fit":("list","fresh"),"dev":("hold",),"test":("query","boundary")}[name]:
            raise ValueError("wrong data partition")
    return part


def arrays(folder,rows):
    for r in rows:
        path=folder/(r["sha"]+".npz")
        if digest(path)!=r["feature"]:
            raise ValueError("cache drift")
        with np.load(path,allow_pickle=False) as data:
            yield data["global_vector"],data["local"].astype("f")


def validate(groups):
    for key in ("id","sha"):
        used=set()
        for data in groups:
            values=[r[key] for r in data["rows"]]
            if len(set(values))!=len(values) or used.intersection(values):
                raise ValueError("overlap across data partitions")
            used.update(values)
    for key in ("index","dino","pins"):
        if any(d[key]!=groups[0][key] for d in groups):
            raise ValueError("different sources or backbone")


def train(directory,source,dest,codes):
    fit=partition(directory,"fit")
    dev=partition(directory,"dev")
    validate([fit,dev])
    if digest(source)!=fit["pins"][source.name]:
        raise ValueError("training labels changed")
    old=read(source)
    maps={}
    for name,part in (("fit",fit),("dev",dev)):
        rows=part["rows"]
        expected={(k,i):idx for k in (("list","fresh") if name=="fit" else ("hold",))
                  for i,idx in enumerate(old["splits"][k]["ids"])}
        if {(r["part"],r["offset"]):r["id"] for r in rows}!=expected:
            raise ValueError("wrong training frame order")
        x,t=zip(*arrays(directory/name,rows))
        maps[name]=np.stack(x),np.stack(t)
    if len(set(codes.values()))!=len(codes):
        raise ValueError("non-unique vocabulary")
    classes={}
    blocked={}
    for original,key in codes.items():
        args=[]
        for name,part in (("fit",fit),("dev",dev)):
            targets=[]
            for r in part["rows"]:
                truth=old["splits"][r["part"]]["truth"].get(original)
                targets.append(-1 if not truth or r["offset"] in truth[1] else int(r["offset"] in truth[0]))
            y=np.array(targets)
            x,t=maps[name]
            eligible=y>=0
            args.extend((x[eligible],t[eligible],y[eligible]))
        anchor=None
        labels=["cone","post","bump","barrier","fence","tire","triangle"]
        if original in labels and len(old.get("refs",[]))>labels.index(original):
            offset,*box=old["refs"][labels.index(original)]
            if offset not in old["splits"]["list"]["truth"][original][0]:
                raise ValueError("not a confirmed positive anchor")
            i=next(i for i,r in enumerate(fit["rows"]) if r["part"]=="list" and r["offset"]==offset)
            grid=maps["fit"][1][i,1:].reshape(16,16,384)
            anchor=grid[fc.cells(box,(1,1))].mean(axis=(0,1))-grid.mean(axis=(0,1))
        try:
            params=fc.fit_class(*args,anchor=anchor)
        except ValueError as exc:
            if str(exc) not in {"insufficient binary training support","missing calibration support",
                                  "non-discriminating calibration","no verified positive development predictions"}:
                raise
            blocked[key]=str(exc)
            continue
        classes[key]={k:v.tolist() if isinstance(v,np.ndarray) else v for k,v in params.items()}
    if not classes:
        raise ValueError("no eligible categories")
    bundle=dict(version=fc.VERSION,code=hashlib.sha256(Path(fc.__file__).read_bytes().replace(b"\r\n",b"\n")).hexdigest(),
                mode="shadow",origin="image-level visual review",classes=classes,blocked=blocked,
                labels=digest(source),dino=fit["dino"],index=fit["index"],
                manifests={k:digest(directory/k/"manifest.json") for k in maps},trainer=digest(Path(__file__)))
    with dest.open("x",encoding="utf8") as f:
        json.dump(bundle,f,sort_keys=True,allow_nan=False)
    print(digest(dest),{k:(v["cut"],v["dev_precision"],v["dev_recall"]) for k,v in classes.items()},blocked)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("features",type=Path)
    p.add_argument("labels",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--vocabulary",type=Path)
    a=p.parse_args()
    if a.output.name in ("",".",".."):
        raise ValueError("need new local file")
    train(local_root(a.features),a.labels,local_root(a.output.parent)/a.output.name,
          read(a.vocabulary) if a.vocabulary else CODES)
