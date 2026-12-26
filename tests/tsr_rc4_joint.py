"""Detection plus fine labels on V3 group-held-out frames. Diagnostic only.

Legacy heads may have seen these frames historically. This is not a release test.
"""
import argparse
from collections import defaultdict
import io
import json
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))

from tsr_country import digest, taxonomy, checked as model_file
from tsr_rc4_tiles import checked, PINS, CLASSES, COUNTRIES
from tsr_rc4_chain import wait_for
from tsr_rc3_local import local_root
from tsr_geometry import bounds
from tsr_mining import candidates
from tsr_acceptance import pairs, metric, score
from tsr_training_guard import training_lease
from tsr_v4 import PARENT


def quality(rows,classes):
    per={}
    micro=[0,0,0]
    frame=[0,0,0]
    for code in classes:
        if code=="Other":
            continue
        selected=[([g for g in gt if g["code"]==code],
                   [p for p in pred if p["code"]==code and p["confidence"]>=.70]) for gt,pred in rows]
        tp=sum(sum(1 for _ in pairs(g,p,.50)) for g,p in selected)
        counts=[tp,sum(len(p) for _,p in selected)-tp,sum(len(g) for g,_ in selected)-tp]
        present=[sum(bool(g and p) for g,p in selected),sum(bool(p and not g) for g,p in selected),
                 sum(bool(g and not p) for g,p in selected)]
        per[code]=dict(box=metric(*counts),frame=metric(*present))
        micro=[a+b for a,b in zip(micro,counts)]
        frame=[a+b for a,b in zip(frame,present)]
    return dict(frames=len(rows),detection=score(rows),classified=metric(*micro),
                frame_class=metric(*frame),per_class=per)


def subset(v,dataset,cap):
    meta=json.loads((dataset/"prepare.json").read_bytes())
    if meta["pins"]!=PINS or meta["pilot_per_country"]:
        raise ValueError("partial dataset")
    selected=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    groups=defaultdict(list)
    for line in checked(dataset,"manifest.jsonl",meta["manifest_sha"]).splitlines():
        r=json.loads(line)
        if r["split"]!="val":
            continue
        if (r["kind"]!="full" or r["image_sha"]!=r["sha"] or
                selected[r["sha"]]!=dict(path=r["path"],country=r["country"],split="val")):
            raise ValueError("invalid validation frame")
        groups[r["country"]].append(r)
    return {cc:sorted(groups[cc],key=lambda r:r["sha"])[:cap] for cc in COUNTRIES}


def execute(v,manifest,dataset,run,out):
    import torch
    import numpy as np
    from torch.nn.functional import normalize
    from transformers import AutoImageProcessor, AutoModel
    from ultralytics import YOLO
    from PIL import Image
    from train_per_country_heads import map_xml_object_to_class, ResidualMLP, CosineHead
    if not torch.cuda.is_available() or digest(manifest)!=manifest.parent.name:
        raise ValueError("expected GPU and pinned source bundle")
    torch.set_num_threads(3)
    torch.cuda.set_per_process_memory_fraction(.49)
    base=json.loads(manifest.read_bytes())
    for f,pin in base["backbone_hashes"].items():
        if digest(f)!=pin:
            raise ValueError("encoder weights changed")
    classifier=json.loads((run/"heads/report.json").read_bytes())
    trained=json.loads((run/"detector/trained.json").read_bytes())
    weights=[v/"tsr_sign_global_v3.pt",run/"detector/fit/weights/last.pt"]
    if [digest(w) for w in weights]!=[PARENT,trained["sha"]]:
        raise ValueError("detector drift")
    detectors=[YOLO(str(w)) for w in weights]
    if any(list(m.names.values())!=list(CLASSES) for m in detectors):
        raise ValueError("class mismatch")
    classes=taxonomy(model_file(manifest.parent,base["taxonomy"]))
    paths=base["backbones"]
    processors=[AutoImageProcessor.from_pretrained(p,local_files_only=True) for p in paths]
    sig,dino=[AutoModel.from_pretrained(p,local_files_only=True,torch_dtype=torch.float16).cuda().eval()
              for p in paths]
    def load(cc,new):
        if new:
            path=run/"heads"/cc/"head_v1.pt"
            if digest(path)!=classifier["countries"][cc]["sha256"]:
                raise ValueError("head drift")
        else:
            path=model_file(manifest.parent,base["routes"][cc]["head"])
        ck=torch.load(path,map_location="cpu",weights_only=True)
        labels=ck["labels"]
        if (ck["country"]!=cc or not set(labels)<=classes.keys() or
                [ck["siglip_path"],ck["dino_path"]]!=paths or not 0<ck["temp"]<100):
            raise ValueError("class, feature or country mismatch")
        a,b=ResidualMLP(1920,len(labels)),CosineHead(1920,len(labels))
        a.load_state_dict(ck["m1"])
        b.load_state_dict(ck["m2"])
        return a.eval(),b.eval(),ck["protos"].float(),ck["temp"],labels
    def predict(image,model,size,head):
        a,b,proto,temp,labels=head
        bgr=np.asarray(image)[:,:,::-1].copy()
        result,=model.predict(bgr,device=0,conf=.35,batch=1,imgsz=size,save=False,verbose=False)
        if not result.boxes.data.is_cuda:
            raise RuntimeError("unexpected CPU fallback")
        hits=candidates(result.boxes.data.cpu().tolist(),.35)
        for start in range(0,len(hits),8):
            crops=[]
            batch=hits[start:start+8]
            for item in batch:
                x,y,r,t=item["box"]
                pad=.14*max(r-x,t-y)
                crops.append(image.crop((max(0,int(x-pad)),max(0,int(y-pad)),
                                         min(image.width,int(r+pad)),min(image.height,int(t+pad)))))
            u,z=[proc(images=crops,return_tensors="pt").pixel_values.to("cuda",dtype=torch.float16)
                 for proc in processors]
            feat=normalize(sig.get_image_features(pixel_values=u).float(),dim=-1)
            toks=dino(pixel_values=z).last_hidden_state
            detail=normalize(torch.cat([toks[:,0],toks[:,1:].mean(1)],dim=1).float(),dim=-1)
            f=normalize(torch.cat([feat*.75,detail*.66],dim=1),dim=-1).cpu()
            probs=((.48*a(f)+.37*b(f)+.15*(f@proto.T)*14)/temp).softmax(1)
            if not torch.isfinite(probs).all():
                raise ValueError("invalid confidence")
            for hit,p in zip(batch,probs):
                hit.update(code=labels[int(p.argmax())],confidence=float(p.max()))
        return hits
    doc=dict(diagnostic_only=True,approved=[],scope="internal GT, detector + classifier only",
             version="joint-rc4-1",parent=manifest.parent.name,detector=trained["sha"],
             heads=digest(run/"heads/report.json"),countries={},limit=128,thresholds=[.35,.70])
    held=subset(v,dataset,doc["limit"])
    with (out/"evidence.jsonl").open("x") as log,torch.inference_mode():
        for cc,entries in held.items():
            if not entries:
                doc["countries"][cc]=dict(status="missing_validation")
                continue
            heads=[load(cc,new) for new in (False,True)]
            before,after=[],[]
            for r in entries:
                if torch.cuda.mem_get_info()[0] < 2600*(1<<20):
                    raise RuntimeError("insufficient reserve")
                file=Path(r["path"])
                im=Image.open(io.BytesIO(checked(v/"raw",file,r["sha"]))).convert("RGB")
                xml=ET.fromstring(checked(v/"raw",file.with_suffix(".xml"),r["xml_sha"]))
                gt=[dict(code=map_xml_object_to_class(obj.attrib),box=bounds(obj.attrib))
                    for obj in xml.findall(".//TrafficSign/Object")]
                if len(gt)!=r["boxes"] or any(g["code"] not in classes for g in gt):
                    raise ValueError("annotation drift")
                old,new=[predict(im,m,size,h) for m,size,h in zip(detectors,(960,1152),heads)]
                print(json.dumps(dict(country=cc,sha=r["sha"],gt=gt,before=old,after=new),
                                 allow_nan=False),file=log)
                before.append((gt,old))
                after.append((gt,new))
            doc["countries"][cc]=dict(before=quality(before,classes),after=quality(after,classes))
            log.flush()
            print(cc,len(entries),flush=True)
    (out/"joint.json").write_text(json.dumps(doc,indent=2,allow_nan=False))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for key in ("v3","manifest","dataset","run","output"):
        cli.add_argument(key,type=Path)
    cli.add_argument("--unit",required=True)
    opts=cli.parse_args()
    run=local_root(opts.run)
    state=wait_for(run/"status.json",opts.unit)
    if state["phase"]!="review_required":
        raise ValueError("expected complete training pipeline")
    for f,pin in state["hashes"].items():
        if digest(run/f)!=pin:
            raise ValueError("report changed")
    if opts.output.name in ("",".",".."):
        raise ValueError("fresh output required")
    out=local_root(opts.output.parent)/opts.output.name
    out.mkdir()
    os.environ.update(YOLO_CONFIG_DIR=str(local_root(out)),YOLO_OFFLINE="true",
                      HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",YOLO_AUTOINSTALL="false")
    with training_lease():
        execute(local_root(opts.v3),opts.manifest.resolve(strict=True),local_root(opts.dataset),run,local_root(out))
