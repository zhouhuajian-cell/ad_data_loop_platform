"""Process-local shared perception models, without task or reference state."""
from functools import lru_cache
from threading import RLock

VERSION = "visual-1.0-rc1"
_LOCK = RLock()
import os

PHRASES = {"三角警示牌":"red emergency warning triangle","减速带":"speed bump",
           "防撞桶":"crash cushion barrel","锥桶":"traffic cone"}


def overlap(a,b):
    x = max(0,min(a[2],b[2])-max(a[0],b[0]))
    y = max(0,min(a[3],b[3])-max(a[1],b[1]))
    return x*y/max(1e-12,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-x*y)


class VisualEngine:
    def __init__(self, labels, device="cpu"):
        import torch
        from transformers import AutoProcessor, AutoModel, AutoModelForZeroShotObjectDetection
        self.device = device
        self.labels = labels
        detector = core.GROUND
        encoder = core.DINO
        self.proc = AutoProcessor.from_pretrained(detector,local_files_only=True)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(
            detector,local_files_only=True).eval().to(device)
        self.encoder = encoder
        self.visual = None
        self.set_labels(labels)

    def set_labels(self,labels):
        self.labels = labels
        self.text = ". ".join(labels.values())+"."
        self.spans = []
        offset = 1
        for phrase in labels.values():
            length = len(self.proc.tokenizer.encode(phrase,add_special_tokens=False))
            self.spans.append(slice(offset,offset+length))
            offset += length+1
        if offset>255:
            raise ValueError("Grounding prompt too long")

    def describe(self, images):
        from transformers import AutoProcessor, AutoModel
        if __package__:
            from .perception_features import describe
        else:
            from perception_features import describe
        with _LOCK:
            if self.visual is None:
                self.pre = AutoProcessor.from_pretrained(self.encoder,local_files_only=True)
                self.visual = AutoModel.from_pretrained(self.encoder,local_files_only=True).eval().to(self.device)
            return describe(self.pre,self.visual,self.device,images)

    def detect(self,image,threshold):
        import torch
        from sahi.slicing import get_slice_bboxes
        w,h = image.size
        tiles = get_slice_bboxes(h,w,h,max(1,round(.58*w)),overlap_width_ratio=.2)
        hits = []
        for x,y,u,v in [(0,0,w,h)]+tiles:
            view = image.crop((x,y,u,v))
            data = self.proc(images=view,text=self.text,return_tensors="pt",
                             size={"shortest_edge":480,"longest_edge":800}).to(self.device)
            with torch.inference_mode():
                out = self.model(**data)
                prob = out.logits[0].sigmoid()
                scores = torch.stack([prob[:,s].amax(1) for s in self.spans],1)
                conf,idx = scores.max(1)
                keep = conf>=threshold
                boxes = out.pred_boxes[0,keep].cpu().tolist()
            for (cx,cy,bw,bh),k,score in zip(boxes,idx[keep].tolist(),conf[keep].tolist()):
                box = [max(x,round(x+(cx-bw/2)*(u-x))),max(y,round(y+(cy-bh/2)*(v-y))),
                       min(u,round(x+(cx+bw/2)*(u-x))),min(v,round(y+(cy+bh/2)*(v-y)))]
                if min(box[2]-box[0],box[3]-box[1])>=7:
                    hits.append(dict(label=list(self.labels)[k],score=round(score,5),box=box,
                                     source="grounding-dino" if u-x==w else "sahi"))
        chosen = []
        for hit in sorted(hits,key=lambda a:-a["score"]):
            if not any(old["label"]==hit["label"] and overlap(old["box"],hit["box"])>.45 for old in chosen):
                chosen.append(hit)
        return chosen[:24]


# Models are shared across prompts. Never cache user images or prompt-specific results.
@lru_cache(maxsize=1)
def _shared(device):
    return VisualEngine({"sign":"traffic sign"},device)


def shared(device):
    with _LOCK:
        return _shared(device)


def ground(image, labels, threshold=.35, device="cpu"):
    if core.service_endpoint():
        import numpy as np
        if __package__:
            from .perception_rpc import call
        else:
            from perception_rpc import call
        return call("ground",[np.asarray(image)],labels=labels,threshold=threshold)[0]["hits"]
    import copy
    with _LOCK:
        engine = copy.copy(shared(device))
        engine.set_labels(labels)
        return engine.detect(image,threshold)


if __package__:
    from . import perception_pipeline as core
else:
    import perception_pipeline as core

def enabled():
    return os.environ.get("PERCEPTION_VISUAL_PREVIEW")=="1"


SCENE = {"sign":"traffic sign","person":"pedestrian","car":"car","truck":"truck",
         "bicycle":"bicycle","锥桶":"traffic cone","减速带":"speed bump","路障":"road barrier"}


def observe(bgr, labels=None):
    from PIL import Image
    image = Image.fromarray(bgr[:,:,::-1].copy())
    w,h = image.size
    boxes = ground(image,labels or SCENE,device=os.environ.get("PERCEPTION_DEVICE","cpu"))
    for hit in boxes:
        hit["box"] = [round(value/side,6) for value,side in zip(hit["box"],(w,h,w,h))]
    return dict(version=VERSION,model=core.GROUND,detections=boxes)


def corroborate(evidence, box, label, minimum=.40):
    if not evidence or evidence.get("version")!=VERSION or box is None or len(box)!=4:
        return None
    matches = [hit for hit in evidence["detections"] if hit["label"]==label
               and overlap(box,hit["box"])>=minimum]
    return max(matches,key=lambda h:h["score"],default=None)


def output_evidence(crop, expected, label="sign", phrase="traffic sign"):
    """Independent position check only. Never certify a fine class from a generic prompt."""
    proof = observe(crop,{label:phrase})
    h,w = crop.shape[:2]
    box = [float(v)/side for v,side in zip(expected,(w,h,w,h))]
    return {"visual_version":proof["version"],"visual_match":corroborate(proof,box,label)}
