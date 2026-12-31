"""CPU-only residual adaptation of an existing country classifier with prototype replay."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from torch.nn import functional as F

from train_per_country_heads import ResidualMLP, CosineHead


def train(source, data, country, dest):
    ck=torch.load(source,map_location="cpu",weights_only=True)
    if ck["country"]!=country:
        raise ValueError("wrong country")
    meta=json.loads((data/(country+".json")).read_bytes())
    vectors=torch.tensor(np.load(data/(country+".npy"),allow_pickle=False),dtype=torch.float32)
    if vectors.shape!=(len(meta),ck["d_in"]) or not torch.isfinite(vectors).all():
        raise ValueError("unaligned feature set")
    labels=ck["labels"]
    if data.joinpath("sources.json").exists():
        binding=json.loads(data.joinpath("sources.json").read_bytes())
        if binding["encoder"]!=source.parent.parent.name:
            raise ValueError("embedding source version mismatch")
    if {row[2] for row in meta if row[0] in ("train","synthetic")} & {row[2] for row in meta if row[0] not in ("train","synthetic")}:
        raise ValueError("source leakage")
    idx=[i for i,r in enumerate(meta) if r[0] in ("train","synthetic") and r[1] in labels]
    if not idx:
        raise ValueError("no labeled training crops")
    a=ResidualMLP(ck["d_in"],len(labels))
    b=CosineHead(ck["d_in"],len(labels))
    a.load_state_dict(ck["m1"])
    b.load_state_dict(ck["m2"])
    a.eval()
    b.eval()
    prototypes=F.normalize(ck["protos"].float(),dim=-1)
    def logits(x):
        with torch.no_grad():
            return .48*a(x)+.37*b(x)+.15*(x@prototypes.T)*14
    x=vectors[idx]
    y=torch.tensor([labels.index(meta[i][1]) for i in idx])
    # Do not change feature extraction, the base logits, the label order or temperature.
    # Train a linear residual and fold it into the existing skip projection.
    w=torch.zeros_like(ck["m1"]["skip.weight"],requires_grad=True)
    original=logits(x)
    prior=logits(prototypes)
    weights=torch.bincount(y,minlength=len(labels)).clamp(min=1).float().rsqrt()
    weights=(weights/weights[y].mean()).clamp(.45,3)
    if country=="BR":
        weights[labels.index("Ban_NoEntry")]*=1.5
    opt=torch.optim.LBFGS([w],max_iter=70,line_search_fn="strong_wolfe")
    def cost():
        opt.zero_grad()
        loss=F.cross_entropy(original+x@w.T,y,weight=weights)
        loss=loss+.25*F.cross_entropy(prior+prototypes@w.T,torch.arange(len(labels)))
        loss=loss+.0003*w.square().sum()
        loss.backward()
        return loss
    opt.step(cost)
    if not torch.isfinite(w).all():
        raise ValueError("invalid update")
    w=w.detach()
    def score(phase):
        indices=[i for i,r in enumerate(meta) if r[0]==phase]
        data=vectors[indices]
        truth=[meta[i][1] for i in indices]
        base=logits(data)
        def summary(scores):
            pred=[labels[i] for i in scores.argmax(1).tolist()]
            correct=sum(g==v for g,v in zip(truth,pred))
            return dict(correct=correct,top1=correct/len(truth),
                        confusion=dict(Counter(g+" -> "+v for g,v in zip(truth,pred) if g!=v)))
        return dict(n=len(truth),before=summary(base),after=summary(base+data@w.T))
    report={key:score(key) for key in sorted({r[0] for r in meta})}
    ck["m1"]["skip.weight"]=ck["m1"]["skip.weight"]+w/.48
    ck["version"]=country+"-tsr-residual-rc2"
    ck["parent_sha256"]=hashlib.sha256(source.read_bytes()).hexdigest()
    ck["training_sha256"]=hashlib.sha256(x.numpy().tobytes()+y.numpy().tobytes()).hexdigest()
    ck.pop("metrics",None)
    ck["training_counts"]=dict(Counter(meta[i][1] for i in idx))
    dest.mkdir(exist_ok=False,parents=True)
    torch.save(ck,dest/"head.pt")
    (dest/"metrics.json").write_text(json.dumps(report,indent=2))
    print(country,[(k,v["n"],v["before"]["correct"],v["after"]["correct"]) for k,v in report.items()])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("source",type=Path)
    cli.add_argument("data",type=Path)
    cli.add_argument("country",choices=["CN","BR"])
    cli.add_argument("dest",type=Path)
    torch.set_num_threads(2)
    train(**vars(cli.parse_args()))
