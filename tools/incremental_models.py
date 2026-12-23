"""Offline native detector fine-tuning and sequence learning. No production writes."""
import math
from types import SimpleNamespace

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

VERSION="adaptive-models-1"


def xywh(boxes):
    return torch.cat(((boxes[:,:2]+boxes[:,2:])/2,boxes[:,2:]-boxes[:,:2]),dim=1)


def xyxy(boxes):
    return torch.cat((boxes[:,:2]-boxes[:,2:]/2,boxes[:,:2]+boxes[:,2:]/2),dim=1)


def query_loss(logits,boxes,truth):
    """One-to-one assignment for a single exhaustively reviewed phrase."""
    from scipy.optimize import linear_sum_assignment
    from torchvision.ops import generalized_box_iou
    target=torch.as_tensor(truth,dtype=boxes.dtype,device=boxes.device).reshape(-1,4)
    if len(target)>len(boxes):
        raise ValueError("more objects than queries")
    labels=torch.zeros_like(logits)
    regression=logits.new_zeros(())
    if len(target):
        l1=torch.cdist(boxes,xywh(target),p=1)
        giou=generalized_box_iou(xyxy(boxes),target)
        costs=5*l1-2*giou-logits.sigmoid()[:,None]
        ii,jj=linear_sum_assignment(costs.detach().cpu().numpy())
        labels[ii]=1
        regression=(5*l1[ii,jj]+2*(1-giou[ii,jj])).mean()
    ce=F.binary_cross_entropy_with_logits(logits,labels,reduction="none")
    focal=ce*(labels-logits.sigmoid()).square()
    return regression+focal.sum()/max(len(target),1)


class Adapter:
    def parameters(self):
        return {k:p for k,p in self.net.named_parameters() if p.requires_grad}

    def snapshot(self):
        return {k:p.detach().cpu().clone() for k,p in self.parameters().items()}

    @torch.no_grad()
    def restore(self,weights):
        params=self.parameters()
        if set(params)!=set(weights):
            raise ValueError("incompatible checkpoint parameters")
        for k,p in params.items():
            w=weights[k]
            if w.shape!=p.shape or not torch.isfinite(w).all():
                raise ValueError("invalid parameter "+k)
            p.copy_(w)

    def step(self,example,truth,optimizer):
        optimizer.zero_grad(set_to_none=True)
        loss=self.loss(example,truth)
        if not torch.isfinite(loss):
            raise ValueError("non-finite loss")
        loss.backward()
        norm=nn.utils.clip_grad_norm_(list(self.parameters().values()),1.,error_if_nonfinite=True)
        optimizer.step()
        return float(loss.detach()),float(norm)


class Yolo(Adapter):
    """Train native YOLOv8 box and class branches, never infer missing classes as absent."""
    def __init__(self,profile,device):
        import perception_engine as engine
        from ultralytics.utils import DEFAULT_CFG_DICT
        core=engine.core
        if core.service_endpoint():
            raise RuntimeError("use a separate offline training process without the inference socket")
        family=profile["family"]
        weights={"yolo":core.OBJECT_MODEL,"tsr":core.SIGN_MODEL,"world":core.WORLD}
        names=profile.get("prompts",[])
        if family=="world" and not names:
            raise ValueError("world vocabulary required")
        model=engine.detector(weights[family],names if family=="world" else None)
        self.net=model.model.float().to(device).eval().requires_grad_(False)
        self.device=device
        self.index=list(model.names.values()).index(profile["phrase"])
        self.size=profile.get("size",640)
        if not 128<=self.size<=1536 or self.size%32:
            raise ValueError("invalid input size")
        if isinstance(self.net.args,dict):
            self.net.args=SimpleNamespace(**{**DEFAULT_CFG_DICT,**self.net.args})
        self.head=self.net.model[-1]
        for branch in (self.head.cv2,self.head.cv3):
            for layer in branch:
                layer[-1].requires_grad_(True)
        # Keep batch normalization statistics fixed even on single-frame updates.

    def prepare(self,image):
        import cv2
        a=np.asarray(image.convert("RGB"))
        height,width=a.shape[:2]
        ratio=self.size/max(height,width)
        w,h=max(1,round(width*ratio)),max(1,round(height*ratio))
        left,top=(self.size-w)//2,(self.size-h)//2
        canvas=np.full((self.size,self.size,3),114,np.uint8)
        canvas[top:top+h,left:left+w]=cv2.resize(a,(w,h))
        x=torch.from_numpy(canvas).permute(2,0,1).unsqueeze(0).to(self.device).float()/255
        return x,x.new_tensor([w,h,w,h]),x.new_tensor([left,top,left,top])

    def loss(self,image,truth):
        x,scale,pad=self.prepare(image)
        boxes=x.new_tensor(truth).reshape(-1,4)
        batch=dict(img=x,batch_idx=x.new_zeros(len(boxes)),
                   cls=x.new_full((len(boxes),1),self.index),
                   bboxes=xywh((boxes*scale+pad)/self.size))
        self.head.training=True
        try:
            pred=self.net(x)
            scores=pred["scores"]
            mask=torch.zeros_like(scores)
            mask[:,self.index,:]=1
            pred["scores"]=scores*mask+scores.detach()*(1-mask)
            return self.net.loss(batch,preds=pred)[0].sum()
        finally:
            self.head.training=False

    def forward(self,image):
        x,scale,pad=self.prepare(image)
        out=self.net(x)[0][0].T
        return out[:,4+self.index],(xyxy(out[:,:4])-pad)/scale


class Grounding(Adapter):
    """Fine-tune the last Grounding DINO decoder layer and bounding-box MLP."""
    def __init__(self,profile,device):
        from transformers import AutoProcessor,AutoModelForZeroShotObjectDetection
        from perception_pipeline import GROUND
        self.device=device
        self.size=profile.get("size",480)
        self.phrase=profile["phrase"].strip().rstrip(".")
        self.proc=AutoProcessor.from_pretrained(GROUND,local_files_only=True)
        self.net=AutoModelForZeroShotObjectDetection.from_pretrained(
            GROUND,local_files_only=True).to(device).eval().requires_grad_(False)
        self.net.model.decoder.layers[-1].requires_grad_(True)
        self.net.bbox_embed[-1].requires_grad_(True)
        self.tokens=len(self.proc.tokenizer.encode(self.phrase,add_special_tokens=False))
        if not 0<self.tokens<253:
            raise ValueError("invalid grounding phrase")

    def queries(self,image):
        batch=self.proc(images=image,text=self.phrase+".",return_tensors="pt",
                        size=dict(shortest_edge=self.size,longest_edge=round(self.size*5/3))).to(self.device)
        out=self.net(**batch)
        return out.logits[0,:,1:1+self.tokens].amax(-1),out.pred_boxes[0]

    def loss(self,image,truth):
        return query_loss(*self.queries(image),truth)

    def forward(self,image):
        logits,boxes=self.queries(image)
        return logits.sigmoid(),xyxy(boxes)


class DinoPatches(Grounding):
    """DINOv2 has no detector head. Adapt its final transformer block and a dense box head."""
    def __init__(self,profile,device):
        from transformers import AutoImageProcessor,AutoModel
        from perception_pipeline import DINO
        self.device=device
        self.proc=AutoImageProcessor.from_pretrained(DINO,local_files_only=True)
        backbone=AutoModel.from_pretrained(DINO,local_files_only=True).requires_grad_(False)
        backbone.encoder.layer[-1].requires_grad_(True)
        backbone.layernorm.requires_grad_(True)
        head=nn.Linear(backbone.config.hidden_size,5)
        nn.init.constant_(head.bias[0],-4.)
        self.net=nn.ModuleDict(dict(backbone=backbone,head=head)).to(device).eval()
        self.size=profile.get("size",336)
        if self.size%backbone.config.patch_size:
            raise ValueError("size must be divisible by patch size")

    def queries(self,image):
        if image.size!=(self.size,self.size):
            image=image.resize((self.size,self.size))
        x=self.proc(images=image,do_center_crop=False,do_resize=False,return_tensors="pt")
        tokens=self.net["backbone"](**x.to(self.device)).last_hidden_state[0,1:]
        y=self.net["head"](tokens)
        n=math.isqrt(len(y))
        if n*n!=len(y):
            raise ValueError("patch grid changed")
        grid=torch.arange(n,device=self.device)
        r,c=torch.meshgrid(grid,grid,indexing="ij")
        centers=(torch.stack([c,r],-1).reshape(-1,2)+y[:,:2].sigmoid())/n
        return y[:,4],torch.cat([centers,(y[:,2:4]-2).sigmoid()],1)


class Temporal(Adapter):
    """GRU learns the ordered observation sequence, not a bag of keyframes."""
    def __init__(self,profile,device):
        self.device=device
        self.features=113 if profile.get("sensors") else 79
        self.net=nn.ModuleDict(dict(gru=nn.GRU(self.features,48,batch_first=True),
                                    output=nn.Linear(48,1))).to(device)

    def logits(self,sequence):
        x=torch.as_tensor(sequence,dtype=torch.float32,device=self.device)
        if x.ndim!=2 or x.shape[1]!=self.features or not 3<=len(x)<=512 or not torch.isfinite(x).all():
            raise ValueError("invalid temporal window")
        _,hidden=self.net["gru"](x[None])
        return self.net["output"](hidden[-1]).reshape(())

    def loss(self,sequence,truth):
        value=self.logits(sequence)
        return F.binary_cross_entropy_with_logits(value,value.new_tensor(float(truth)))

    def forward(self,sequence):
        return float(self.logits(sequence).detach().sigmoid())


def create(profile,device):
    return {"tsr":Yolo,"yolo":Yolo,"world":Yolo,"grounding_dino":Grounding,
            "dinov2":DinoPatches,"temporal":Temporal}[profile["family"]](profile,device)


@torch.no_grad()
def predict(adapter,example,profile):
    threshold=profile["threshold"]
    if not 0<threshold<1:
        raise ValueError("invalid frozen threshold")
    result=adapter.forward(example)
    if isinstance(adapter,Temporal):
        if not math.isfinite(result):
            raise ValueError("non-finite event prediction")
        return int(result>=threshold)
    from torchvision.ops import nms
    scores,boxes=result
    if not torch.isfinite(scores).all() or not torch.isfinite(boxes).all():
        raise ValueError("non-finite detections")
    boxes=boxes.clamp(0,1)
    valid=(scores>=threshold)&(boxes[:,2:]>boxes[:,:2]).all(1)
    boxes,scores=boxes[valid],scores[valid]
    return boxes[nms(boxes,scores,profile["nms"])[:300]].cpu().tolist()
