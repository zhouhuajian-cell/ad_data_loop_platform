"""Pinned medium P2 detector. All writes go to a fresh, local experiment directory."""
from pathlib import Path
from contextlib import nullcontext
import argparse
import json
import os
import shutil
import time
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_fit_full import verify, write
from tsr_rc4_tiles import CLASSES, checked, PINS
from tsr_training_guard import training_lease
from tsr_v3_mine import free

SCRIPT=Path(__file__).resolve()
VERSION="tsr-p2-4.0-rc5"
PRETRAIN=Path("/opt/ad_mining/yolov8m-worldv2.pt")
SOURCE="22222b71ede9a59ef7e7eb060e3b58d94f63ae0b0f16b6d53e76cd188b4fb913"
ARCH="ba54363e9f283e8f60b0fa0843eb37115093338d6f9273ccd4f74f60639754f4"
DATA="50b7ff9ab55ada6c762990bf06c6e20f29eb357932d1406716e83141836acec9"
SIZES=(1536,1408,1280)
EPOCHS=15
RESERVE=3000


def config(out):
    local_root(out)
    os.chdir(out)
    cache=out/"cache"
    cache.mkdir(exist_ok=True)
    local_root(cache)
    for k in ("YOLO_CONFIG_DIR","MPLCONFIGDIR","XDG_CACHE_HOME","TMPDIR","TORCH_HOME","CUDA_CACHE_PATH"):
        os.environ[k]=str(cache)
    os.environ.update(YOLO_OFFLINE="true",YOLO_AUTOINSTALL="false",NO_ALBUMENTATIONS_UPDATE="1",
                      HF_HUB_OFFLINE="1",WANDB_MODE="disabled")


def architecture():
    import ultralytics
    arch=Path(ultralytics.__file__).parent/"cfg/models/v8/yolov8-p2.yaml"
    if digest(arch)!=ARCH or digest(PRETRAIN)!=SOURCE:
        raise ValueError("P2 architecture or local backbone changed")
    return str(arch.with_name("yolov8m-p2.yaml"))


def check_model(model):
    if [int(x) for x in model.stride]!=[4,8,16,32] or model.model[-1].nc!=len(CLASSES):
        raise ValueError("P2 or class count changed")
    if sum(p.numel() for p in model.parameters())!=25054172:
        raise ValueError("unexpected model scale")


def transfer():
    from ultralytics.nn.tasks import DetectionModel, load_checkpoint
    model=DetectionModel(architecture(),nc=len(CLASSES),verbose=False)
    check_model(model)
    source,_=load_checkpoint(str(PRETRAIN),device="cpu")
    # Copy the complete compatible backbone only. World attention and text heads
    # have no equivalent in the closed-set P2 detector.
    for i in range(10):
        if type(source.model[i])!=type(model.model[i]):
            raise ValueError("incompatible backbone layer")
        model.model[i].load_state_dict(source.model[i].state_dict(),strict=True)
    return model


def check_manifest(data):
    if digest(data/"prepare.json")!=DATA:
        raise ValueError("unexpected source manifest")
    meta=json.loads((data/"prepare.json").read_bytes())
    if (meta["pins"]!=PINS or meta["pilot_per_country"] or meta["names"]!=list(CLASSES)
            or meta["counts"]["train"]!=63694 or meta["counts"]["full_train"]!=47310
            or meta["counts"]["tiles"]!=16384 or meta["counts"]["val"]!=8260):
        raise ValueError("incomplete GT or slices")
    return meta


def clone(data,out,small=False):
    meta=check_manifest(data)
    records=[json.loads(s) for s in checked(data,"manifest.jsonl",meta["manifest_sha"]).splitlines()]
    if small:
        # Include dense frames in the CUDA admission test. No benchmark inputs.
        records=sorted((r for r in records if r["split"]=="train"),key=lambda r:-r["boxes"])[:8]
        records+=[dict(r,split="val",from_train=True) for r in records[:2]]
    if shutil.disk_usage(out).free < (4 if small else 100)*(1<<30):
        raise RuntimeError("local disk reserve")
    d=out/"dataset"
    for split in ("train","val"):
        for kind in ("images","labels"):
            (d/kind/split).mkdir(parents=True)
    for r in records:
        split=r["split"]
        for kind,ext,k in (("images","jpg","image_sha"),("labels","txt","label_sha")):
            name=r["name"]+"."+ext
            src="train" if r.get("from_train") else split
            raw=checked(data,Path(kind)/src/name,r[k])
            with (d/kind/split/name).open("xb") as f:
                f.write(raw)
    spec=dict(path=str(d),train="images/train",val="images/val",names=list(CLASSES))
    write(out/"data.yaml",spec)
    write(out/"ready.json",dict(source=DATA,manifest=meta["manifest_sha"],small=small,
                                yaml=digest(out/"data.yaml"),count=len(records)))


def prepare(v,data,out):
    check_manifest(data)
    verify(v,data)
    clone(data,out)
    print("private training copy complete",flush=True)


def run(data,out,kind,size,resume=False):
    import torch
    cpu=kind=="cpu"
    probe=kind!="fit"
    if not cpu and (not torch.cuda.is_available() or torch.cuda.device_count()!=1):
        raise RuntimeError("requires single GPU")
    torch.set_num_threads(3)
    if probe:
        clone(data,out,True)
    ready=json.loads((out/"ready.json").read_bytes())
    meta=check_manifest(data)
    if (ready["source"]!=DATA or ready["small"]!=probe or ready["yaml"]!=digest(out/"data.yaml")
            or ready["manifest"]!=meta["manifest_sha"] or ready["count"]!=(10 if probe else 71954)):
        raise ValueError("wrong training split")
    if size not in SIZES and not (cpu and size==320):
        raise ValueError("invalid resolution")
    with nullcontext() if cpu else training_lease():
        if not cpu:
            if free()<9300:
                raise RuntimeError("insufficient initial GPU headroom")
            torch.cuda.set_per_process_memory_fraction(.60)
        from ultralytics.models.yolo.detect import DetectionTrainer
        from ultralytics.utils import WEIGHTS_DIR
        from ultralytics.utils.torch_utils import init_seeds

        class SingleImageValidation(DetectionTrainer):
            def get_dataloader(self,dataset_path,batch_size=1,rank=0,mode="train"):
                return super().get_dataloader(dataset_path,1,rank,mode)

        if not cpu and not (WEIGHTS_DIR/"yolo26n.pt").exists():
            if WEIGHTS_DIR.resolve()!=out/"weights":
                raise ValueError("unverified AMP guard path")
            WEIGHTS_DIR.mkdir(exist_ok=True)
            shutil.copyfile("/opt/ad_mining/weights/yolo26n.pt",WEIGHTS_DIR/"yolo26n.pt")
        init_seeds(20261227,deterministic=True)
        last=out/"fit/weights/last.pt"
        args=dict(model=architecture(),data=str(out/"data.yaml"),project=str(out),name="fit",
                  exist_ok=True,epochs=1 if probe else EPOCHS,imgsz=size,batch=1,nbs=1 if probe else 32,
                  workers=0 if probe else 4,device="cpu" if cpu else 0,amp=not cpu,cache=False,
                  optimizer="AdamW",lr0=.0007,lrf=.05,cos_lr=True,warmup_epochs=0. if probe else 1.,
                  warmup_bias_lr=0.,box=9.,dfl=2.,fliplr=0.,flipud=0.,mosaic=0.,close_mosaic=0,
                  mixup=0.,degrees=0.,scale=.15,translate=.03,seed=20261227,
                  patience=6,save=True,save_period=1,plots=False,verbose=False)
        pin=dict(version=VERSION,source=SOURCE,arch=ARCH,dataset=DATA,mode=kind,params=args,
                 init="worldv2-m backbone 0..9",strides=[4,8,16,32],script=digest(SCRIPT),
                 validation_only=True)
        if resume:
            if (probe or not last.is_file() or json.loads((out/"pin.json").read_bytes())!=pin
                    or (out/"trained.json").exists()):
                raise ValueError("incompatible resume")
            args.update(resume=str(last))
        else:
            if (out/"pin.json").exists():
                raise ValueError("new fit directory required")
            write(out/"pin.json",pin)
        trainer=SingleImageValidation(overrides=args)
        if not resume:
            trainer.model=transfer()
        status=dict(epoch=0,min_free_mib=None,peak_mib=0,batches=0,size=size,oom=False)
        def guard(_):
            if shutil.disk_usage(out).free<4*(1<<30):
                raise RuntimeError("low local storage")
            if cpu:
                return
            remaining=free()
            status.update(min_free_mib=min(status["min_free_mib"] or remaining,remaining),
                          peak_mib=torch.cuda.max_memory_reserved()>>20)
            if remaining<RESERVE or status["peak_mib"]>6650:
                raise RuntimeError("low GPU reserve")
        def monitor(t):
            if getattr(t,"_oom_retries",0):
                raise RuntimeError("unexpected GPU memory retry")
            status["batches"]+=1
            if status["batches"]%100==1 or probe:
                guard(t)
                status.update(epoch=t.epoch+1,steps=len(t.train_loader),updated=time.time())
                write(out/"progress.json",status)
        def setup(t):
            check_model(t.model)
            if list(t.model.names.values())!=list(CLASSES) or (not cpu and not t.amp) or t.batch_size!=1:
                raise RuntimeError("AMP or class order mismatch")
            guard(t)
        trainer.add_callback("on_train_start",setup)
        trainer.add_callback("on_train_batch_end",monitor)
        trainer.add_callback("on_val_start",guard)
        trainer.add_callback("on_train_epoch_end",guard)
        trainer.train()
        guard(None)
        if getattr(trainer,"_oom_retries",0) or not status["epoch"]:
            raise RuntimeError("unexpected OOM retry or empty fit")
        write(out/"trained.json",dict(version=VERSION,mode=kind,validation_only=True,
              pin=digest(out/"pin.json"),best=digest(last.with_name("best.pt")),last=digest(last),status=status))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["prepare","cpu","probe","fit"])
    for key in ("v3","data","output"):
        p.add_argument(key,type=Path)
    p.add_argument("--size",type=int,default=1536)
    p.add_argument("--resume",action="store_true")
    a=p.parse_args()
    v,data=local_root(a.v3),local_root(a.data)
    if a.output.name in ("",".","..") or a.output.is_symlink():
        raise ValueError("fresh local output required")
    out=local_root(a.output.parent)/a.output.name
    if any(out==p or p in out.parents for p in (v,data)):
        raise ValueError("output overlaps training sources")
    out.mkdir(exist_ok=a.mode=="fit")
    config(out)
    if a.mode=="prepare":
        prepare(v,data,out)
    else:
        run(data,out,a.mode,a.size,a.resume)
