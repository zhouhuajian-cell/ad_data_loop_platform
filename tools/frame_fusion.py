"""Experimental shared grounding and reference reranking. Models are loaded once per worker."""
import os
import numpy as np

PHRASES = {"三角警示牌":"red emergency warning triangle","减速带":"speed bump",
           "防撞桶":"crash cushion barrel","锥桶":"traffic cone"}


def overlap(a,b):
    x = max(0,min(a[2],b[2])-max(a[0],b[0]))
    y = max(0,min(a[3],b[3])-max(a[1],b[1]))
    return x*y/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-x*y)


class Fusion:
    def __init__(self, labels, device="cpu"):
        import torch
        from transformers import AutoProcessor, AutoModel, AutoModelForZeroShotObjectDetection
        self.device = device
        self.labels = labels
        detector = "IDEA-Research/grounding-dino-tiny"
        encoder = os.environ.get("FRAME_DINO_PATH","facebook/dinov2-small")
        self.proc = AutoProcessor.from_pretrained(detector,local_files_only=True)
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(
            detector,local_files_only=True).eval().to(device)
        self.pre = AutoProcessor.from_pretrained(encoder,local_files_only=True)
        self.visual = AutoModel.from_pretrained(encoder,local_files_only=True).eval().to(device)
        self.text = ". ".join(labels.values())+"."
        self.spans = []
        offset = 1
        for phrase in labels.values():
            length = len(self.proc.tokenizer.encode(phrase,add_special_tokens=False))
            self.spans.append(slice(offset,offset+length))
            offset += length+1
        if offset>255:
            raise ValueError("Grounding prompt too long")

    def features(self,crops):
        import torch
        with torch.inference_mode():
            pixels = self.pre(images=crops,return_tensors="pt").pixel_values.to(self.device)
            vec = self.visual(pixel_values=pixels).last_hidden_state[:,0]
            return torch.nn.functional.normalize(vec.float(),dim=-1).cpu().numpy()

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

    def configure(self, matcher, reference=None):
        self.reference = self.features([reference])[0] if reference is not None else None
        self.matcher = matcher
        matcher.cfg["fusion_models"] = {
            "detector":"IDEA-Research/grounding-dino-tiny",
            "visual":"facebook/dinov2-small",
            "index":"SigLIP IndexFlatIP",
            "slicing":"SAHI",
        }
        self.queries = (matcher.reference[None] if reference is not None else
                        matcher.text[[matcher.names.index(k) for k in self.labels]])

    def merge(self, image, row):
        """Only admit a new box with independent local semantic support."""
        m = self.matcher
        candidates = self.detect(image,m.cfg["confidence"])
        if not candidates and not row:
            return
        if self.reference is not None:
            # Keep user similarity as a hard gate for new crops. DINOv2 only ranks.
            boxes = [t["box"] for t in candidates]
            if row:
                boxes.append(row[0]["box"])
            crops = [image.crop(b) for b in boxes]
            ranked = []
            for start in range(0,len(crops),6):
                batch = crops[start:start+6]
                scores = (m.features(batch)@m.reference).cpu().numpy()
                visual = self.features(batch)@self.reference
                for j,(sim,appearance) in enumerate(zip(scores,visual)):
                    index = start+j
                    if index<len(candidates) and sim<m.cfg["similarity"]:
                        continue
                    match = (dict(label=m.cfg.get("reference_label","参考图相似区域"),
                                  score=round(float(sim),5),box=boxes[index],
                                  source=candidates[index]["source"],expanded=True)
                             if index<len(candidates) else dict(row[0]))
                    match["appearance"] = round(float(appearance),5)
                    match["rank_score"] = round(.7*float(sim)+.3*float(appearance),5)
                    ranked.append(match)
            if ranked:
                row[:] = [max(ranked,key=lambda t:t["rank_score"])]
            return
        for start in range(0,len(candidates),6):
            group = candidates[start:start+6]
            crops = [image.crop(t["box"]) for t in group]
            features = m.features(crops)
            primary = (features@m.text.T).cpu().numpy()
            secondary = (features@m.concepts.T).cpu().numpy()
            for hit,p,s in zip(group,primary,secondary):
                label = hit["label"]
                k = m.names.index(label)
                margin = min(p[k]-np.delete(p,k).max(),s[k]-np.delete(s,k).max())
                if margin<.015 or min(p[k],s[k])<.14:
                    continue
                same = next((old for old in row if old["label"]==label and
                             overlap(old["box"],hit["box"])>.4),None)
                if same is not None:
                    same["grounding_support"] = hit["score"]
                else:
                    row.append(dict(hit,verification_margin=round(float(margin),5),
                                    expanded=True,priority=False))


def build(m, reference=None):
    from frame_screen import LABELS
    labels = {k:PHRASES.get(k,v) for k,v in LABELS.items()
              if reference is not None or k in m.cfg["labels"]}
    engine = Fusion(labels,os.environ.get("FRAME_FUSION_DEVICE",m.device))
    engine.configure(m,reference)
    return engine


def verify_road_context(m, images, rows):
    """Route transverse markings and crash protection to contextual verification.

    A red outline by itself is not sufficient evidence for a warning triangle.
    Keep grounded predictions for that class instead of geometric proposals.
    """
    from frame_road_objects import BUMP, BARREL, refine
    contextual = {BUMP, BARREL}.intersection(m.cfg["labels"])
    if not contextual:
        return
    from types import SimpleNamespace
    worker = SimpleNamespace(cfg={"labels":contextual}, features=m.features,
                             proc=m.proc,model=m.model,device=m.device)
    if hasattr(m,"road_bank"):
        worker.road_bank=m.road_bank
    checked = [[h for h in row if h["label"] in contextual] for row in rows]
    refine(worker,images,checked)
    m.road_bank=worker.road_bank
    for row,new in zip(rows,checked):
        row[:] = [h for h in row if h["label"] not in contextual] + new
