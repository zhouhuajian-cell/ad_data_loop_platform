"""Independent fine-class evidence for offline TSR simulation, never a delivery gate.

Replays the pinned real-crop AT/CZ head_v2 ensemble. No detector output, renderer
asset, SignNet or RC16 predictions enter the score. The check does not verify
speed-limit digits. Reserve all source hashes in the head train/validation pool.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re

from PIL import Image
from tsr_sim_qc3 import _local, _runtime

HEADS = Path("/data/models/tsr_heads_v2")
TRAIN = Path("/data/models/tsr_sign_global/runs/rc18_20261230/locked/train_rc18.json")
TRAIN_SHA = "ad3c67de9b3f9adfdd026f7cbe4cba05406daf02844e3d41d460185da0b3388a"
PINS = {
    "AT": "7aba89602548f87e75c5fad9894174bfb831c11076e1a9c84312b63f59929df0",
    "CZ": "8210ebcc3f451a2a69aac090776d700da1a8ac2e61305cccbdfb3af67b23a9e4",
}
BACKBONES = {
    "siglip_path": ("ea2abad2b7f8a9c1aa5e49a244d5d57ffa71c56f720c94bc5d240ef4d6e1d94a",
                    "adc04928d8fd19a61822584fe0cf2e813e5ebac17f3e49fb1ea096860ae6457b",
                    "f59da2f87c3cd079bd4f8f3037e81b277c60c498e279a8020331f67a5a3157e8"),
    "dino_path": ("ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1",
                  "1809f83e3bdb1609a501a610ad4a742f4fd8ae44d72ca4aa0df52d1f2ac8628d",
                  "14e780d86fa1861f8751f868d7f45425b5feb55c38ca26f152ca5097ab30f828"),
}
MIN_PROB = .65
MIN_MARGIN = .20


def verify(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(2**20), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError("digest mismatch: "+path.name)


def decide(code, labels, probs):
    if (len(labels)<2 or len(labels)!=len(probs) or len(set(labels))!=len(labels)
            or not all(math.isfinite(x) and 0<=x<=1 for x in probs)
            or abs(sum(probs)-1)>.0001):
        raise ValueError("invalid head probabilities")
    top, second = sorted(range(len(probs)),key=probs.__getitem__,reverse=True)[:2]
    pred = labels[top]
    conf = probs[top]
    margin = conf-probs[second]
    evidence = dict(pred=pred,conf=conf,margin=margin,
                    target_conf=probs[labels.index(code)] if code in labels else None)
    decision = "uncertain"
    if code not in labels or code in ("Other","Hard_recog"):
        reason = "uncovered_target"
    elif pred in ("Other","Hard_recog"):
        reason = "head_abstained"
    elif conf < MIN_PROB:
        reason = "low_confidence"
    elif margin < MIN_MARGIN:
        reason = "low_margin"
    elif pred==code:
        decision,reason="support","class_agreement"
    else:
        decision,reason="conflict","different_fine_class"
    return dict(evidence,decision=decision,reason=reason)


class IndependentHead:
    def __init__(self,device):
        import torch
        from transformers import AutoImageProcessor, AutoModel
        self.device=torch.device(device)
        self.dtype=torch.float16 if self.device.type=="cuda" else torch.float32
        self.heads={}
        self.labels={}
        for cc,digest in PINS.items():
            path=HEADS/cc/"head_v2.pt"
            verify(path,digest)
            ck=torch.load(path,map_location="cpu",weights_only=True)
            if (ck["country"]!=cc or ck["version"]!=cc.lower()+"-tsr-head-v2.0.0"
                    or len(ck["labels"])!=20 or not 0<float(ck["temp"])<100):
                raise ValueError("unexpected head_v2 contract")
            for k in ("m1","m2"):
                ck[k]={key:t.float().to(device) for key,t in ck[k].items()}
            ck["protos"]=ck["protos"].float().to(device)
            self.heads[cc]=ck
            self.labels[cc]=ck["labels"]
        self.backbones=[]
        for key,pins in BACKBONES.items():
            root=Path(self.heads["AT"][key])
            if self.heads["CZ"][key]!=str(root):
                raise ValueError("country encoders differ")
            for filename,pin in zip(("model.safetensors","config.json","preprocessor_config.json"),pins):
                verify(root/filename,pin)
            proc=AutoImageProcessor.from_pretrained(str(root),local_files_only=True,use_fast=False)
            net=AutoModel.from_pretrained(str(root),local_files_only=True,
                                          torch_dtype=self.dtype,use_safetensors=True)
            self.backbones.append((proc,net.eval().to(device)))

    def predict(self,cc,crops):
        import torch
        import torch.nn.functional as F
        ck=self.heads[cc]
        with torch.inference_mode():
            (sig_pre,sig),(dino_pre,dino)=self.backbones
            def pixels(pre):
                return pre(images=crops,return_tensors="pt")["pixel_values"].to(self.device,self.dtype)
            a=F.normalize(sig.get_image_features(pixel_values=pixels(sig_pre)).float(),dim=-1)
            d=dino(pixel_values=pixels(dino_pre)).last_hidden_state
            b=F.normalize(torch.cat([d[:,0],d[:,1:].mean(dim=1)],dim=1).float(),dim=-1)
            x=F.normalize(torch.cat([.75*a,.66*b],dim=1),dim=-1)
            if x.size(1)!=ck["d_in"]:
                raise ValueError("feature dimension drift")
            m,c=ck["m1"],ck["m2"]
            y=F.linear(x,m["proj.0.weight"],m["proj.0.bias"])
            y=F.gelu(F.layer_norm(y,(512,),m["proj.1.weight"],m["proj.1.bias"]))
            mlp=F.linear(y,m["cls.weight"],m["cls.bias"])+F.linear(x,m["skip.weight"],m["skip.bias"])
            cosine=18*(x@F.normalize(c["w"],dim=-1).T)+c["b"]
            logits=.48*mlp+.37*cosine+.15*(x@ck["protos"].T)*14.
            return (logits/float(ck["temp"])).softmax(dim=1).cpu().tolist()


def crop(row):
    path=Path(row["path"])
    if not path.is_absolute():
        raise ValueError("absolute simulation path required")
    raw=_local(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=row["output_sha"]:
        raise ValueError("output_sha mismatch")
    with Image.open(io.BytesIO(raw)) as im:
        x,y,r,b=row["box"]
        if not (0<=x<r<=im.width and 0<=y<b<=im.height and min(r-x,b-y)>=3):
            raise ValueError("invalid fine class crop")
        dx,dy=(r-x)*.08,(b-y)*.08
        area=(max(0,round(x-dx)),max(0,round(y-dy)),min(im.width,round(r+dx)),min(im.height,round(b+dy)))
        return im.crop(area).convert("RGB")


def evaluate(lines, model, reserved, batch=24):
    if not 1<=batch<=128:
        raise ValueError("batch must be 1..128")
    rows=[]
    groups=defaultdict(list)
    def flush():
        for cc,items in groups.items():
            scores=model.predict(cc,[img for _,img in items])
            if len(scores)!=len(items):
                raise ValueError("incomplete head predictions")
            for (rec,_),prob in zip(items,scores):
                rec.update(decide(rec["code"],model.labels[cc],prob))
        groups.clear()
        yield from rows
        rows.clear()

    for i,line in enumerate(lines,1):
        rec=dict(line=i,idx=None,path=None,sha=None,output_sha=None,country=None,code=None,
                 pred=None,conf=None,target_conf=None,margin=None,
                 decision="uncertain",reason="invalid_input",judge="head_v2")
        rows.append(rec)
        try:
            row=json.loads(line)
            for k in ("idx","path","sha","output_sha","country","code"):
                rec[k]=row.get(k)
            cc=row["country"]
            if not isinstance(cc,str) or not isinstance(row["code"],str):
                raise ValueError("invalid country or code")
            rec["head_sha"]=PINS.get(cc)
            if not re.fullmatch("[0-9a-f]{64}",row["sha"]):
                raise ValueError("malformed source SHA")
            verify(Path(row["original"]),row["sha"])
            img=crop(row)
            rec["source_overlap"]=row["sha"] in reserved
            rec["target_covered"]=row["code"] in model.labels.get(cc,[]) and row["code"] not in ("Other","Hard_recog")
            if rec["source_overlap"]:
                rec["reason"]="head_source_overlap"
            elif cc not in model.labels:
                rec["reason"]="unsupported_country"
            elif not rec["target_covered"]:
                rec["reason"]="uncovered_target"
            else:
                groups[cc].append((rec,img))
        except (ValueError,KeyError,TypeError,AttributeError,OverflowError,OSError) as exc:
            rec["error"]=str(exc)[:140]
        if len(rows)==batch:
            yield from flush()
    yield from flush()


def run(src,dest,device="cuda",batch=24):
    src,dest=_local(src),_local(dest)
    if os.path.lexists(dest):
        raise FileExistsError(dest)
    verify(TRAIN,TRAIN_SHA)
    reserved={r["sha"] for r in json.loads(TRAIN.read_bytes())}
    counts=Counter()
    reasons=Counter()
    with _runtime(dest.parent):
        model=IndependentHead(device)
        tmp=Path.cwd()/"semantic.jsonl"
        with src.open("rb") as lines,tmp.open("w",encoding="utf8") as output:
            for r in evaluate(lines,model,reserved,batch):
                output.write(json.dumps(r,allow_nan=False)+"\n")
                counts[r["decision"]]+=1
                reasons[r["reason"]]+=1
        os.link(tmp,dest)
    return dict(decisions=dict(counts),reasons=dict(reasons))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--device",choices=("cuda","cpu"),default="cuda")
    p.add_argument("--batch",type=int,default=24)
    a=p.parse_args()
    summary=run(a.input,a.output,a.device,a.batch)
    print(json.dumps(summary))
    if summary["reasons"].get("invalid_input"):
        raise SystemExit(2)
