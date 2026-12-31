"""Bounded small-sign pilot. Private training copies, no changes to the primary detector."""
from pathlib import Path
from collections import Counter
import argparse
import json
import os
import shutil

from tsr_rc4_tiles import PINS, COUNTRIES, checked, objects, tile_labels, inventory, sha
from tsr_rc3_local import local_root
from tsr_country import digest
from tsr_mining import CLASSES
from tsr_training_guard import training_lease
from tsr_v3_mine import free
from tsr_v4 import PARENT


def prepare(v, tiles, out):
    train,held=inventory(v)
    allowed={k:(path,xml,cc) for cc,rows in train.items() for k,path,xml in rows}
    meta=json.loads((tiles/"summary.json").read_bytes())
    if (meta["pins"]!=PINS or meta["split"]!="train" or meta["names"]!=list(CLASSES)
            or meta["version"]!="rc4-tiles-1"):
        raise ValueError("invalid training metadata")
    rows=[json.loads(line) for line in checked(tiles,"tiles.jsonl",meta["manifest_sha"]).splitlines()]
    if len(rows)!=meta["tiles"] or not rows or len({i["sha"] for i in rows})!=len(rows):
        raise ValueError("invalid training set")
    for tag in ("images","labels"):
        for split in ("train","val"):
            (out/tag/split).mkdir(parents=True)
    def save(name,split,jpg,txt):
        (out/"images"/split/(name+".jpg")).write_bytes(jpg)
        (out/"labels"/split/(name+".txt")).write_bytes(txt)
    for item in rows:
        key=item["sha"]
        path,xml,cc=allowed[key]
        if (cc!=item["country"] or xml!=item["xml_sha"] or key in held or item["tile_sha"] in held
                or item["split"]!="train" or str(path)!=item["path"]):
            raise ValueError("training provenance changed")
        save(key,"train",checked(tiles,"images/train/"+key+".jpg",item["tile_sha"]),
             checked(tiles,"labels/train/"+key+".txt",item["label_sha"]))
        # Rebuild all labels from the same XML so the full frame also keeps its tiny signs.
        w,h=item["size"]
        boxes=objects(checked(v/"raw",path.with_suffix(".xml"),xml),w,h)
        labels=tile_labels(boxes,(0,0,w,h))
        if not labels:
            raise ValueError("unverified original")
        save(key+"-full","train",checked(v/"raw",path,key),("\n".join(labels)+"\n").encode())
    # Small deterministic development check, never the external benchmark.
    val=Counter()
    keys=[]
    source=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    for key,entry in sorted(source.items()):
        if entry["split"]!="val" or val[entry["country"]]>=16:
            continue
        labels=v/"dataset/labels/val"/(key+".txt")
        if not labels.is_file():
            continue
        txt=labels.read_bytes()
        save(key,"val",checked(v,"dataset/images/val/"+key+".jpg",key),txt)
        val[entry["country"]]+=1
        keys.append([key,sha(txt)])
    # V3 has only one ID recording group, entirely assigned to training.
    # Never borrow from the external eight-country test to fill this development gap.
    if set(val)!=set(COUNTRIES)-{"ID"}:
        raise ValueError("missing development country")
    config=dict(path=str(out),train="images/train",val="images/val",names=list(CLASSES))
    (out/"data.yaml").write_text(json.dumps(config))
    return dict(version="tsr-detail-rc4-pilot1",parent=PARENT,split_pins=PINS,tiles=meta["manifest_sha"],
                train=len(rows)*2,val=keys,development_counts=val,development_missing=["ID"],validation_only=True,script=digest(Path(__file__)))


def train(v,tiles,out):
    weight=v/"tsr_sign_global_v3.pt"
    if digest(weight)!=PARENT:
        raise ValueError("parent mismatch")
    pin=prepare(v,tiles,out)
    os.chdir(out)
    for name in ("YOLO_CONFIG_DIR","TORCH_HOME","MPLCONFIGDIR","XDG_CACHE_HOME","TMPDIR"):
        os.environ[name]=str(out/"cache")
    (out/"cache").mkdir()
    os.environ.update(YOLO_OFFLINE="true",YOLO_AUTOINSTALL="false",NO_ALBUMENTATIONS_UPDATE="1")
    import torch
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required")
    with training_lease():
        torch.cuda.set_per_process_memory_fraction(.42)
        torch.set_num_threads(2)
        from ultralytics import YOLO
        (out/"weights").mkdir()
        shutil.copyfile("/opt/ad_mining/weights/yolo26n.pt",out/"weights/yolo26n.pt")
        model=YOLO(str(weight))
        if list(model.names.values())!=list(CLASSES):
            raise ValueError("detector taxonomy changed")
        status=dict(batches=0,min_free_mib=free())
        def guard(_):
            remaining=free()
            status.update(min_free_mib=min(status["min_free_mib"],remaining),
                          reserved_mib=torch.cuda.max_memory_reserved()//(1<<20))
            if remaining<2500:
                raise RuntimeError("GPU reserve reached")
        def watch(trainer):
            status["batches"]+=1
            if status["batches"]%50==1:
                guard(trainer)
                status.update(epoch=trainer.epoch+1,steps=len(trainer.train_loader))
                (out/"progress.tmp").write_text(json.dumps(status))
                (out/"progress.tmp").replace(out/"progress.json")
        model.add_callback("on_train_batch_end",watch)
        model.add_callback("on_val_start",guard)
        params=dict(name="fit",epochs=3,imgsz=960,batch=3,workers=3,device=0,amp=True,cache=False,
                    optimizer="AdamW",lr0=.0001,lrf=.1,cos_lr=True,warmup_epochs=.2,warmup_bias_lr=0.,
                    box=9.,dfl=2.,fliplr=0.,mosaic=0.,close_mosaic=0,degrees=0.,scale=.12,translate=.03,
                    seed=20261226,plots=False,verbose=False)
        (out/"pilot.json").write_text(json.dumps(dict(pin,params=params),indent=2))
        model.train(data=str(out/"data.yaml"),project=str(out),**params)
        guard(None)
        candidate=out/"fit/weights/last.pt"
        (out/"trained.json").write_text(json.dumps(dict(version=pin["version"],pin=digest(out/"pilot.json"),
            parent=PARENT,sha=digest(candidate),validation_only=True,status=status),indent=2))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for key in ("v3","tiles","out"):
        cli.add_argument(key,type=Path)
    args=cli.parse_args()
    parent=local_root(args.out.parent)
    if args.out.name in ("",".",".."):
        raise ValueError("new output directory required")
    output=parent/args.out.name
    output.mkdir()
    train(local_root(args.v3),local_root(args.tiles),local_root(output))
