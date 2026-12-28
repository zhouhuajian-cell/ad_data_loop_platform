"""Low-LR fine-tuning of a verified RC5 P2 teacher with an exhaustive, balanced order."""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import shutil
import time

from tsr_rc3_local import local_root
from tsr_country import digest
from tsr_rc4_tiles import CLASSES
from tsr_rc5_detector import config, check_model, architecture, write
from tsr_rc8_gt import VERSION, new_dir
from tsr_rc8_data import verify
from tsr_rc8_stage import raw_pair, save
from tsr_rc8_sampler import SEED, PlannedSampler, schedule
from tsr_training_guard import training_lease
from tsr_v3_mine import free

SCRIPT = Path(__file__).resolve()
RESERVE = 3200
PEAK = 5900
INITIAL = 9300
NEG_WEIGHT = .33
INPUT = 1536


def checks(remaining, peak, retries):
    if retries or remaining<RESERVE or peak>PEAK:
        raise RuntimeError("GPU reserve or retry limit")


def pilot(rows, data, dest, cpu, mixed_views=False):
    chosen=[]
    parts={"train":[],"val":[]}
    for row in rows:
        parts[row["split"]].append(row)
    # Include a dense frame, the largest square input, and actual negative batches.
    for kind in ("full","mixed","dim","flat","tile","tiny","negative","weak"):
        group=[r for r in parts["train"] if r["kind"]==kind]
        if group:
            group.sort(key=lambda r:(-r["boxes"],r["name"]))
            chosen.append(group[0])
    chosen+=sorted((r for r in parts["train"] if r not in chosen),
                   key=lambda r:(-r["boxes"], r["name"]))[:12-len(chosen)]
    if len(chosen)!=12 or not any(not r["boxes"] for r in chosen):
        raise ValueError("incomplete probe")
    chosen+=sorted(parts["val"],key=lambda r:-r["boxes"])[:2]
    for k in ("images","labels"):
        for split in parts:
            (dest/k/split).mkdir(parents=True)
    for r in chosen:
        save(dest,r,*raw_pair(data,r))
    write(dest/"data.yaml",dict(path=str(dest),train="images/train",val="images/val",names=list(CLASSES)))
    if mixed_views:
        names=[r["name"] for r in chosen[:12]]
        if not any(n.startswith("weak_") for n in names):
            raise ValueError("missing camera sample")
        return [names[i:i+4] for i in (0,4,8)] if cpu else [names]
    order,_=schedule(chosen[:12],3 if cpu else 1,4 if cpu else 12)
    return order


def train(data,pin,parent,model_sha,out,mode,resume=False,workers=4,single_front=False,variant=None):
    version=VERSION
    names=list(CLASSES)
    verify_network=check_model
    if single_front:
        import tsr_rc9_detector as single
        if resume:
            raise ValueError("stock resume rebuilds a different classifier")
        version=single.VERSION
        names=[single.NAME]
        verify_network=single.check
    cpu=mode=="cpu"
    probe=mode!="fit"
    if digest(parent)!=model_sha or resume and probe:
        raise ValueError("unexpected parent or resume")
    if variant:
        if not single_front or resume:
            raise ValueError("front-only isolated experiment")
        version=variant.version
        verify_network=variant.check
    records,plan,stamp=(variant.verify if variant else verify)(data,pin)
    expected={r["name"]:r["boxes"] for r in records if r["split"]=="train"}
    if probe:
        subset=new_dir(out/"pilot")
        plan=pilot(records,data,subset,cpu,bool(variant))
        data=subset
    config(out)
    import torch
    import cv2
    if cpu != (os.environ.get("CUDA_VISIBLE_DEVICES")=="") or torch.cuda.is_available()==cpu:
        raise RuntimeError("device isolation mismatch")
    cv2.setNumThreads(1)
    torch.set_num_threads(2 if cpu else 3)
    torch.set_num_interop_threads(1)
    size=320 if cpu else (variant.size if variant else INPUT)
    status=dict(peak_mib=0,min_free_mib=None,batches=0,epoch=0,step=0,passes=len(plan),
                steps=len(plan[0]),size=size,oom=False,negative_steps=0,boxes_seen=0,started=time.time())
    with nullcontext() if cpu else training_lease():
        if not cpu:
            if torch.cuda.device_count()!=1 or free()<INITIAL:
                raise RuntimeError("GPU not idle")
            torch.cuda.set_per_process_memory_fraction(.55)
        from ultralytics.nn.tasks import load_checkpoint
        from ultralytics.models.yolo.detect import DetectionTrainer
        from ultralytics.data.build import InfiniteDataLoader,seed_worker
        from ultralytics.data.augment import RandomHSV
        from ultralytics.utils import WEIGHTS_DIR, torch_utils
        from ultralytics.utils.torch_utils import init_seeds

        torch_utils.NUM_THREADS=2
        init_seeds(SEED, deterministic=True)
        if not cpu and not (WEIGHTS_DIR/"yolo26n.pt").exists():
            if WEIGHTS_DIR.resolve()!=out/"weights":
                raise ValueError("unverified AMP cache")
            WEIGHTS_DIR.mkdir(exist_ok=True)
            shutil.copyfile("/opt/ad_mining/weights/yolo26n.pt",WEIGHTS_DIR/"yolo26n.pt")

        class ReplayTrainer(DetectionTrainer):
            seen=0
            initial=0
            def get_dataset(self):
                result=super().get_dataset()
                if single_front:
                    if result["nc"]!=1:
                        raise ValueError("single class mapping disabled")
                    result["names"]={0:names[0]}
                return result

            def build_dataset(self,*args,**kwargs):
                ds=super().build_dataset(*args,**kwargs)
                if single_front:
                    for path,entry in zip(ds.im_files,ds.labels):
                        if entry["cls"].any() or len(entry["cls"])!=counts[Path(path).stem]:
                            raise RuntimeError("single class mapping changed foreground")
                return ds
            def get_dataloader(self,dataset_path,batch_size=1,rank=0,mode="train"):
                if mode!="train":
                    loader=super().get_dataloader(dataset_path,1,rank,mode)
                    if len(loader.dataset)!=(2 if probe else 8260):
                        raise RuntimeError("validation coverage drift")
                    return loader
                ds=self.build_dataset(dataset_path,mode,1)
                if rank!=-1 or not ds.rect:
                    raise RuntimeError("single-device rectangular training required")
                # A zero-degree RandomPerspective still removes sub-2px annotations.
                # Keep YOLO's native LetterBox and Format, then insert only photometric jitter.
                ds.augment=False
                ds.transforms=ds.build_transforms(self.args)
                ds.transforms.insert(1,RandomHSV(self.args.hsv_h,self.args.hsv_s,self.args.hsv_v))
                ds.augment=True
                sampler=PlannedSampler([Path(p).stem for p in ds.im_files],plan,self.initial)
                gen=torch.Generator().manual_seed(SEED)
                return InfiniteDataLoader(dataset=ds,batch_size=1,sampler=sampler,shuffle=False,
                                          num_workers=self.args.workers,collate_fn=ds.collate_fn,
                                          pin_memory=not cpu,worker_init_fn=seed_worker,generator=gen,
                                          prefetch_factor=2 if self.args.workers else None)

            def preprocess_batch(self,batch):
                order=plan[self.epoch]
                name=Path(batch["im_file"][0]).stem
                if len(batch["im_file"])!=1 or self.seen>=len(order) or name!=order[self.seen]:
                    raise RuntimeError("unexpected actual sample order: "+name)
                deliberate=name.startswith("negative_")
                if len(batch["cls"])!=expected[name] or deliberate!=(len(batch["cls"])==0):
                    raise RuntimeError("foreground count drift or unregistered negative: "+name)
                status["boxes_seen"]+=len(batch["cls"])
                self.seen+=1
                batch=super().preprocess_batch(batch)
                if variant and (not probe or cpu):
                    variant.transform(batch,name,self.epoch)
                if not probe and name.startswith(("flat_","dim_")) and self.seen%2:
                    # Keep original views too. Mild exposure compensation never changes a box.
                    batch["img"]=batch["img"].clamp(0,1).pow(.78)
                return batch

        def scale_negative(module, inputs, output):
            if module.training and inputs and isinstance(inputs[0],dict) and not len(inputs[0]["cls"]):
                status["negative_steps"]+=1
                loss,details=output
                return loss*NEG_WEIGHT,details
            if (variant and module.training and inputs and isinstance(inputs[0],dict)
                    and Path(inputs[0]["im_file"][0]).stem.startswith("weak_")):
                loss,details=output
                return loss*.25,details
            return output

        def guard(t):
            if shutil.disk_usage(out).free<50*(1<<30):
                raise RuntimeError("local SSD reserve")
            if cpu:
                return
            remaining=free()
            status["peak_mib"]=torch.cuda.max_memory_reserved()>>20
            status["min_free_mib"]=min(remaining,status["min_free_mib"] or remaining)
            checks(remaining,status["peak_mib"],getattr(t,"_oom_retries",0))

        def progress(t):
            status.update(updated=time.time())
            write(out/"progress.json",status)

        def start(t):
            verify_network(t.model)
            if (list(t.model.names.values())!=names or (not cpu and not t.amp)
                    or t.batch_size!=1 or t.start_epoch!=t.initial or t.epochs!=len(plan)
                    or len(t.train_loader)!=len(plan[0]) or t.model is t.ema.ema):
                raise RuntimeError("training contract mismatch")
            # Register on the training module only, after EMA creation. No custom layer in weights.
            t.neg_hook=t.model.register_forward_hook(scale_negative)
            guard(t)

        def step(t):
            status.update(batches=status["batches"]+1,step=t.seen,epoch=t.epoch+1)
            if probe or status["batches"]%80==1:
                guard(t)
                progress(t)

        def end(t):
            if t.seen!=len(plan[t.epoch]):
                raise RuntimeError("training pass incomplete")
            status["completed"]=t.epoch+1
            guard(t)
            progress(t)

        args=dict(model=architecture(),data=str(data/"data.yaml"),project=str(out),name="fit",exist_ok=True,
                  epochs=len(plan),imgsz=size,batch=1,nbs=1 if probe else 32,rect=True,
                  workers=0 if probe else workers,device="cpu" if cpu else 0,amp=not cpu,cache=False,
                  optimizer="AdamW",lr0=.000075,lrf=.14,cos_lr=True,warmup_epochs=0. if probe else .12,
                  warmup_bias_lr=0.,box=9.,dfl=2.,fliplr=0.,flipud=0.,mosaic=0.,close_mosaic=0,
                  mixup=0.,degrees=0.,scale=0.,translate=0.,shear=0.,perspective=0.,hsv_v=.28,
                  hsv_h=.008,hsv_s=.35,seed=SEED,patience=0,save=True,save_period=1,plots=False,verbose=False)
        if variant:
            args.update(model=variant.arch(),lr0=variant.rate)
        if single_front:
            counts={r["name"]:r["boxes"] for r in records}
            args.update(single_cls=True)
        bound=dict(version=version,mode=mode,parent=model_sha,source=str(parent),data_pin=pin,params=args,
                   schedule=stamp["plan"],negative_weight=NEG_WEIGHT,code=digest(SCRIPT),validation_only=True)
        if single_front:
            bound.update(transfer=digest(Path(single.__file__)),classes=names)
        if variant:
            bound.update(experiment=variant.code,weak_weight=.25)
        last=out/"fit/weights/last.pt"
        if resume:
            if not last.is_file() or json.loads((out/"pin.json").read_bytes())!=bound or (out/"trained.json").exists():
                raise ValueError("incompatible resumption")
            args["resume"]=str(last)
        else:
            if (out/"pin.json").exists():
                raise ValueError("cannot overwrite experiment")
            write(out/"pin.json",bound)
        t=ReplayTrainer(overrides=args)
        if resume:
            _,ckpt=load_checkpoint(str(last),device="cpu")
            t.initial=int(ckpt["epoch"])+1
            if not 0<t.initial<len(plan):
                raise ValueError("invalid recovery checkpoint")
            del ckpt
        else:
            model,ckpt=load_checkpoint(str(parent),device="cpu",fuse=False)
            del ckpt
            if variant:
                t.model=variant.build(model.float())
            else:
                check_model(model)
                if list(model.names.values())!=list(CLASSES):
                    raise ValueError("parent label drift")
                t.model=single.transfer(model.float()) if single_front else model.float()
            del model
            t.model.criterion=None
        t.add_callback("on_train_start",start)
        t.add_callback("on_train_epoch_start",lambda x:setattr(x,"seen",0))
        t.add_callback("on_train_batch_end",step)
        t.add_callback("on_val_start",guard)
        t.add_callback("on_train_epoch_end",end)
        try:
            t.train()
            guard(t)
        except BaseException as exc:
            status["error"]=str(exc)[:500]
            status["oom"]=isinstance(exc,torch.cuda.OutOfMemoryError) or bool(getattr(t,"_oom_retries",0))
            progress(t)
            raise
        finally:
            if hasattr(t,"neg_hook"):
                t.neg_hook.remove()
        if (status.get("completed")!=len(plan) or status["batches"]!=sum(len(p) for p in plan[t.initial:])
                or status["boxes_seen"]!=sum(expected[n] for p in plan[t.initial:] for n in p)
                or status["negative_steps"]!=sum(n.startswith("negative_") for p in plan[t.initial:] for n in p)
                or digest(parent)!=model_sha or getattr(t,"_oom_retries",0)):
            raise RuntimeError("incomplete fit or model drift")
        progress(t)
        result=dict(version=version,mode=mode,data=pin,parent=model_sha,pin=digest(out/"pin.json"),
                    status=status,best=digest(last.with_name("best.pt")),last=digest(last),
                    approved=[],validation_only=True)
        write(out/"trained.json",result)
        print("final",result,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("cpu","probe","fit"))
    p.add_argument("data",type=Path)
    p.add_argument("data_pin")
    p.add_argument("parent",type=Path)
    p.add_argument("weight_sha")
    p.add_argument("out",type=Path)
    p.add_argument("--resume",action="store_true")
    a=p.parse_args()
    data=local_root(a.data)
    out=local_root(a.out) if a.resume else new_dir(a.out)
    if out==data or data in out.parents or out in data.parents:
        raise ValueError("dataset overlap")
    train(data,a.data_pin,a.parent.resolve(),a.weight_sha,out,a.mode,a.resume)
