"""Ground-truth supervised student with online classification and localization distillation."""
import argparse
from pathlib import Path
import json
import os
import time
import shutil
from tsr_country import digest
from tsr_rc5_detector import clone, config, write, DATA, check_model, VERSION, RESERVE
from tsr_rc3_local import local_root
from tsr_training_guard import training_lease
from tsr_v3_mine import free
from tsr_v4 import PARENT
from tsr_mining import CLASSES
from tsr_cascade import RC7

SCRIPT=Path(__file__).resolve()


def transfer_loss(student,teacher):
    """Match P3-P5 by stride. Preserve P2 in the teacher only."""
    import torch
    from torch.nn import functional as F
    if (len(teacher["feats"])!=4 or len(student["feats"])!=3
            or any(a.shape[-2:]!=b.shape[-2:] for a,b in zip(student["feats"],teacher["feats"][1:]))):
        raise ValueError("unaligned detector pyramid")
    off=teacher["feats"][0].shape[-2]*teacher["feats"][0].shape[-1]
    scores=teacher["scores"][:,:,off:].detach().float()
    logits=student["scores"].float()
    if logits.shape!=scores.shape or student["boxes"].shape!=teacher["boxes"][:,:,off:].shape:
        raise ValueError("teacher/student output mismatch")
    p=scores.sigmoid()
    confidence=p.amax(dim=1)
    mask=confidence.ge(.35)
    if not mask.any():
        return logits.sum()*0
    w=confidence[mask]
    truth=p.transpose(1,2)[mask]
    loss=F.binary_cross_entropy_with_logits(logits.transpose(1,2)[mask],truth,reduction="none").sum(-1)
    def bins(value):
        return value.transpose(1,2)[mask].float().reshape(len(w),4,-1)
    loc=F.kl_div(bins(student["boxes"]).log_softmax(-1),
                 bins(teacher["boxes"][:,:,off:].detach()).softmax(-1),reduction="none").sum(-1).mean(-1)
    return ((loss+.5*loc)*w).sum()/w.sum().clamp_min(1)


class Distill:
    def __init__(self,gt,teacher):
        self.gt,self.teacher=gt,teacher
        self.calls=self.informative=0

    def __call__(self,preds,batch):
        import torch
        regular,items=self.gt(preds,batch)
        if not torch.is_grad_enabled():
            return regular,items
        with torch.no_grad():
            raw=self.teacher(batch["img"])[1]
        value=transfer_loss(preds,raw)
        if not torch.isfinite(value):
            raise RuntimeError("invalid distillation loss")
        self.calls+=1
        self.informative+=int(value.detach()>0)
        return regular+.25*value*batch["img"].shape[0]/regular.numel(),items


def train(v,data,teacher,out,kind,resume):
    import torch
    cpu=kind=="cpu"
    probe=kind!="fit"
    if not cpu and not torch.cuda.is_available():
        raise RuntimeError("GPU required")
    torch.set_num_threads(3)
    if not cpu:
        if free()<9200:
            raise RuntimeError("GPU busy")
        torch.cuda.set_per_process_memory_fraction(.52)
    from ultralytics.nn.tasks import load_checkpoint
    from ultralytics.models.yolo.detect import DetectionTrainer
    from ultralytics.utils import WEIGHTS_DIR
    small=v/"tsr_sign_global_v3.pt"
    big=teacher/"fit/weights/best.pt"
    meta=json.loads((teacher/"trained.json").read_bytes())
    if (meta["version"]!=VERSION or meta["mode"]!=("cpu" if cpu else "fit") or digest(small)!=PARENT
            or digest(big)!=meta["best"] or digest(teacher/"pin.json")!=meta["pin"]):
        raise ValueError("unverified parent")
    if not resume:
        clone(data,out,probe)
    ready=json.loads((out/"ready.json").read_bytes())
    if ready["source"]!=DATA or ready["small"]!=probe or digest(out/"data.yaml")!=ready["yaml"]:
        raise ValueError("data drift")
    if not cpu and not (WEIGHTS_DIR/"yolo26n.pt").exists():
        if WEIGHTS_DIR.resolve()!=out/"weights":
            raise ValueError("unexpected AMP workspace")
        WEIGHTS_DIR.mkdir(exist_ok=True)
        shutil.copyfile("/opt/ad_mining/weights/yolo26n.pt",WEIGHTS_DIR/"yolo26n.pt")
    class Trainer(DetectionTrainer):
        def get_dataloader(self,dataset_path,batch_size=1,rank=0,mode="train"):
            return super().get_dataloader(dataset_path,1 if mode=="val" else batch_size,rank,mode)
    params=dict(model=str(small),data=str(out/"data.yaml"),project=str(out),name="fit",
        exist_ok=True,epochs=1 if probe else 6,imgsz=320 if cpu else 960,batch=1 if cpu else 2,
        nbs=1 if probe else 32,workers=0 if probe else 4,device="cpu" if cpu else 0,
        amp=not cpu,cache=False,optimizer="AdamW",lr0=.00012,lrf=.08,warmup_epochs=0 if probe else .3,
        warmup_bias_lr=0.,cos_lr=True,fliplr=0.,flipud=0.,mosaic=0.,close_mosaic=0,mixup=0.,
        scale=.12,translate=.025,seed=20261227,save_period=1,plots=False,verbose=False)
    pin=dict(version=RC7,teacher=meta["best"],student=PARENT,data=DATA,params=params,
             code=digest(SCRIPT),mode=kind,validation_only=True)
    if resume:
        if probe or json.loads((out/"pin.json").read_bytes())!=pin or (out/"trained.json").exists():
            raise ValueError("incompatible checkpoint")
        params["resume"]=str(out/"fit/weights/last.pt")
    else:
        write(out/"pin.json",pin)
    trainer=Trainer(overrides=params)
    status=dict(min_free_mib=None,peak_mib=0)
    def setup(t):
        if not cpu and not t.amp:
            raise RuntimeError("AMP disabled")
        model,_=load_checkpoint(str(big),device=t.device)
        check_model(model)
        if (list(model.names.values())!=list(CLASSES) or list(t.model.names.values())!=list(CLASSES)
                or list(t.model.stride.tolist())!=[8,16,32]):
            raise ValueError("incompatible distillation targets")
        model.eval().requires_grad_(False)
        # Attach after EMA construction. Checkpoints contain only the student.
        t.model.criterion=Distill(t.model.init_criterion(),model)
    def guard(t):
        if not cpu:
            left=free()
            status.update(peak_mib=torch.cuda.max_memory_reserved()>>20,
                          min_free_mib=min(left,status["min_free_mib"] or left))
            if left<RESERVE or status["peak_mib"]>5700:
                raise RuntimeError("insufficient reserve")
    def tick(t):
        kd=t.model.criterion
        if getattr(t,"_oom_retries",0):
            raise RuntimeError("GPU memory retry")
        if probe or kd.calls%100==1:
            guard(t)
            status.update(calls=kd.calls,informative=kd.informative,epoch=t.epoch+1,
                          steps=len(t.train_loader),updated=time.time())
            write(out/"progress.json",status)
    trainer.add_callback("on_train_start",setup)
    trainer.add_callback("on_train_batch_end",tick)
    trainer.add_callback("on_val_start",guard)
    trainer.train()
    guard(None)
    if not status.get("calls") or (not probe and not status["informative"]):
        raise RuntimeError("no knowledge transfer")
    saved=out/"fit/weights/best.pt"
    reloaded,_=load_checkpoint(str(saved),device="cpu")
    if isinstance(getattr(reloaded,"criterion",None),Distill) or list(reloaded.stride.tolist())!=[8,16,32]:
        raise ValueError("student checkpoint includes teacher")
    write(out/"trained.json",dict(version=RC7,pin=digest(out/"pin.json"),best=digest(saved),
          teacher=meta["best"],mode=kind,status=status,validation_only=True))


if __name__=="__main__":
    from contextlib import nullcontext
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=["cpu","probe","fit"])
    for k in ("v3","data","teacher","out"):
        p.add_argument(k,type=Path)
    p.add_argument("--resume",action="store_true")
    a=p.parse_args()
    inputs=[local_root(x) for x in (a.v3,a.data,a.teacher)]
    if a.out.name in ("",".","..") or a.out.is_symlink():
        raise ValueError("fresh output required")
    out=local_root(a.out.parent)/a.out.name
    out.mkdir(exist_ok=a.resume)
    config(out)
    with nullcontext() if a.kind=="cpu" else training_lease():
        train(*inputs,out,a.kind,a.resume)
