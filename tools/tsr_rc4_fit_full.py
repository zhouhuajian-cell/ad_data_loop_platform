"""Fit an isolated 1152px detector on verified originals and source-matched detail views."""
from collections import Counter
from pathlib import Path
import argparse
import json
import os
import shutil
import tempfile
import time

from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS, checked, CLASSES
from tsr_rc4_full import INPUT_COUNTS, code_pins
from tsr_training_guard import training_lease
from tsr_v3_mine import free
from tsr_v4 import PARENT


def write(file,data):
    with tempfile.NamedTemporaryFile(dir=file.parent,mode="w",delete=False) as f:
        json.dump(data,f,allow_nan=False,indent=2,sort_keys=True)
    Path(f.name).replace(file)


def verify(v,dataset,allow_pilot=False):
    doc=json.loads((dataset/"prepare.json").read_bytes())
    if (doc["version"]!="rc4-full-1" or doc["pilot_per_country"] and not allow_pilot
            or doc["pins"]!=PINS or doc["names"]!=list(CLASSES) or doc["code"]!=code_pins()
            or doc["source"]!=str(v) or doc["counts"]["negatives"]):
        raise ValueError("dataset, version or code mismatch")
    if not allow_pilot and doc["selected"]!=sum(INPUT_COUNTS.values()):
        raise ValueError("partial dataset")
    spec=json.loads(checked(dataset,"dataset.yaml",doc["yaml_sha"]))
    if spec!=dict(path=str(dataset),train="images/train",val="images/val",names=list(CLASSES)):
        raise ValueError("dataset path or taxonomy changed")
    checked(dataset,"excluded.jsonl",doc["excluded_sha"])
    sources=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    held={item["sha"] for group in json.loads(checked(v,"holdout-all/test.json",
          PINS["holdout-all/test.json"])).values() for item in group}
    if held.intersection(sources):
        raise ValueError("independent test overlap")
    entries={"train":set(),"val":set()}
    seen=set()
    counts=Counter()
    rows=checked(dataset,"manifest.jsonl",doc["manifest_sha"])
    for row in map(json.loads,rows.splitlines()):
        part,name,key=row["split"],row["name"],row["sha"]
        if (row["kind"] not in ("tile","full") or name!=row["kind"]+"_"+key
                or sources[key]["split"]!=part or row["image_sha"] in held or row["image_sha"] in seen
                or (row["kind"]=="tile" and part!="train") or name in entries[part]):
            raise ValueError("invalid or duplicated image")
        entries[part].add(name)
        seen.add(row["image_sha"])
        counts[part]+=1
        counts["tiles" if row["kind"]=="tile" else "full_"+part]+=1
        checked(dataset,f"images/{part}/{name}.jpg",row["image_sha"])
        checked(dataset,f"labels/{part}/{name}.txt",row["label_sha"])
    for part,stems in entries.items():
        for folder,ext in [("images",".jpg"),("labels",".txt")]:
            if {p.name for p in (dataset/folder/part).iterdir()}!={s+ext for s in stems}:
                raise ValueError("unexpected training files")
    if any(counts[n]!=doc["counts"][n] for n in ("train","val","tiles","full_train","full_val")):
        raise ValueError("incorrect dataset counts")
    return doc


def fit(v,dataset,out,resume):
    parent=v/"tsr_sign_global_v3.pt"
    if digest(parent)!=PARENT:
        raise ValueError("detector version changed")
    doc=verify(v,dataset)
    params=dict(name="fit",exist_ok=True,epochs=5,imgsz=1152,batch=4,workers=5,device=0,
                amp=True,cache=False,optimizer="AdamW",lr0=.00014,lrf=.075,cos_lr=True,
                warmup_epochs=.25,warmup_bias_lr=0.,box=9.,dfl=2.,fliplr=0.,mosaic=0.,
                close_mosaic=0,degrees=0.,scale=.16,translate=.035,seed=20261226,
                save=True,save_period=1,plots=False,verbose=False)
    pin=dict(version="tsr-detail-rc4-full1",parent=PARENT,split_pins=PINS,
             preparation=digest(dataset/"prepare.json"),spec=doc["yaml_sha"],samples=doc["counts"],
             script=digest(Path(__file__).resolve()),params=params,validation_only=True)
    marker=out/"pilot.json"
    if resume:
        if (out/"trained.json").exists() or json.loads(marker.read_bytes())!=pin:
            raise ValueError("resume requires the identical incomplete run")
    else:
        write(marker,pin)
    os.chdir(out)
    for name in ("YOLO_CONFIG_DIR","TORCH_HOME","MPLCONFIGDIR","XDG_CACHE_HOME","TMPDIR"):
        os.environ[name]=str(out/"cache")
    (out/"cache").mkdir(exist_ok=resume)
    os.environ.update(YOLO_OFFLINE="true",YOLO_AUTOINSTALL="false",NO_ALBUMENTATIONS_UPDATE="1")
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required")
    with training_lease():
        torch.set_num_threads(3)
        torch.cuda.set_per_process_memory_fraction(.52)
        from ultralytics import YOLO
        (out/"weights").mkdir(exist_ok=resume)
        shutil.copyfile("/opt/ad_mining/weights/yolo26n.pt",out/"weights/yolo26n.pt")
        last=out/"fit/weights/last.pt"
        restart=resume and last.exists()
        model=YOLO(str(last if restart else parent))
        if list(model.names.values())!=list(CLASSES):
            raise ValueError("detector taxonomy changed")
        status=dict(batches=0,min_free_mib=free(),resumed=restart)
        def guard(_):
            left=free()
            status.update(min_free_mib=min(status["min_free_mib"],left),
                          reserved_mib=torch.cuda.max_memory_reserved()>>20)
            if left<2500 or shutil.disk_usage(out).free<4*(1<<30):
                raise RuntimeError("hardware reserve low")
        def watch(trainer):
            status["batches"]+=1
            if status["batches"]%100==1:
                guard(trainer)
                status.update(epoch=trainer.epoch+1,steps=len(trainer.train_loader),updated=time.time())
                write(out/"progress.json",status)
        model.add_callback("on_train_batch_end",watch)
        model.add_callback("on_val_start",guard)
        if restart:
            model.train(resume=True,device=0)
        else:
            model.train(data=str(dataset/"dataset.yaml"),project=str(out),**params)
        guard(None)
        if status.get("epoch")!=params["epochs"]:
            raise RuntimeError("incomplete training")
        write(out/"trained.json",dict(version=pin["version"],pin=digest(marker),parent=PARENT,
              sha=digest(last),best_sha=digest(last.with_name("best.pt")),validation_only=True,status=status))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for k in ("v3","dataset","output"):
        cli.add_argument(k,type=Path)
    cli.add_argument("--resume",action="store_true")
    cli.add_argument("--check-demo",action="store_true")
    opts=cli.parse_args()
    source=local_root(opts.v3)
    data=local_root(opts.dataset)
    if opts.check_demo:
        print(verify(source,data,allow_pilot=True)["counts"])
    else:
        if opts.output.name in ("",".","..") or opts.output.is_symlink():
            raise ValueError("new local experiment required")
        output=local_root(opts.output.parent)/opts.output.name
        if output in (source,data) or source in output.parents or data in output.parents:
            raise ValueError("output overlaps input")
        output.mkdir(exist_ok=opts.resume)
        fit(source,data,local_root(output),opts.resume)
