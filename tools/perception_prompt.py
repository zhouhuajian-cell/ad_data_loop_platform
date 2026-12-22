"""Opt-in visual prompts and mask geometry for the shared perception service."""
from pathlib import Path
import threading
import hashlib
import os
import numpy as np

WEIGHTS = {
    "yoloe-11s-seg.pt": "8e439445c87338b79d9ce21dec109f4621e26df67e94d26ea1a98c1e64dce3e3",
    "sam2.1_t.pt": "3c1e81ca9b037dd39d70a014ddb9a813d6c4c4e12555420db7eaff31689bd4e3",
}


def weight(name):
    path = Path(os.environ["PERCEPTION_LAB_MODELS"]) / name
    with path.open("rb") as f:
        digest = hashlib.sha256()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    if digest.hexdigest() != WEIGHTS[name]:
        raise ValueError("unexpected visual checkpoint")
    return path


def check_box(box, shape):
    coords = np.asarray(box, dtype=np.float32)
    if coords.shape != (4,) or not np.isfinite(coords).all():
        raise ValueError("invalid prompt")
    x,y,r,b = coords
    if not (0 <= x < r <= shape[1] and 0 <= y < b <= shape[0]):
        raise ValueError("prompt outside image")
    return coords


class VisualPrompt:
    """Only one active query per engine. Never share a mutable predictor between prompts."""
    def __init__(self, device):
        self.device = device
        self.model = self.key = None

    def detect(self, reference, box, images):
        from ultralytics import YOLOE
        from ultralytics.models.yolo.yoloe import YOLOEVPSegPredictor
        coords = check_box(box, reference.shape)
        key = (reference.shape, hashlib.sha256(reference.tobytes()).digest(), tuple(coords))
        opts = {}
        if key != self.key:
            self.model = self.key = None
            self.model = YOLOE(str(weight("yoloe-11s-seg.pt")))
            opts = dict(refer_image=reference, predictor=YOLOEVPSegPredictor,
                        visual_prompts=dict(bboxes=coords[None], cls=np.array([0])))
        try:
            out = self.model.predict(images, imgsz=960, device=self.device, verbose=False,
                                     save=False, conf=.15, max_det=20, **opts)
            if len(out) != len(images):
                raise RuntimeError("incomplete visual batch")
            self.key = key
            return [r.boxes.data.float().cpu().numpy() for r in out]
        except Exception:
            self.key = self.model = None
            raise


def mask_geometry(mask, prompt, quality):
    from perception_visual import overlap
    ys,xs = np.nonzero(mask)
    if len(xs) < 32:
        return None
    box = [int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1)]
    if overlap(box,prompt) < .45 or not np.isfinite(quality) or quality < .65:
        return None
    w,h = box[2]-box[0], box[3]-box[1]
    return dict(box=box, aspect=round(w/h,4), fill=round(len(xs)/(w*h),4),
                support=round(float(quality),4))


class Segment:
    def __init__(self, device):
        from ultralytics import SAM
        self.device = device
        self.model = SAM(str(weight("sam2.1_t.pt")))

    def geometry(self, image, box):
        coords = check_box(box, image.shape)
        result = self.model.predict(image, bboxes=[coords.tolist()], imgsz=512,
                                    device=self.device, verbose=False, save=False)[0]
        if result.masks is None or not len(result.masks) or result.boxes is None:
            return None
        mask = result.masks.data[0].cpu().numpy()
        if mask.shape != image.shape[:2]:
            raise ValueError("mask coordinates do not match source")
        return mask_geometry(mask, coords, result.boxes.conf[0].item())


def infer(engine, op, params, arrays, device="cuda"):
    if not os.environ.get("PERCEPTION_LAB_MODELS"):
        raise RuntimeError("visual lab disabled")
    if not arrays or any(a.ndim!=3 or a.shape[2]!=3 or a.dtype!=np.uint8 or
                         min(a.shape[:2])<16 or max(a.shape[:2])>8192 for a in arrays):
        raise ValueError("expected BGR frames")
    if op == "visual_prompt" and 2 <= len(arrays) <= 7:
        model = engine.load((op,device), lambda: VisualPrompt(device))
        return {}, model.detect(arrays[0],params["box"],arrays[1:])
    if op == "segment_prompt" and len(arrays)==1:
        model = engine.load((op,device), lambda: Segment(device))
        return dict(geometry=model.geometry(arrays[0],params["box"])), []
    raise ValueError("invalid visual request")


_local_lock = threading.Lock()


def request(op, images, box):
    import perception_rpc as rpc
    frames = [np.asarray(im.convert("RGB"))[:,:,::-1].copy() for im in images]
    if rpc.endpoint():
        return rpc.call(op,frames,box=list(box))
    # No GPU without the shared server. This adapter is for offline CPU evaluation.
    from perception_server import Engine
    with _local_lock:
        if not hasattr(request,"engine"):
            request.engine = Engine()
        return infer(request.engine,op,{"box":box},frames,"cpu")


def refine_masks(image, hits):
    for hit in hits[:2]:
        if hit.get("region"):
            continue
        geometry = request("segment_prompt",[image],hit["box"])[0]["geometry"]
        if geometry:
            hit["sam2"] = geometry


def supplement(engine, images, rows, ranked):
    """YOLOE proposals need independent local evidence. Preserve high-confidence detections."""
    from perception_visual import overlap
    m = engine.matcher
    selected = [i for i,row in enumerate(rows)
                if (ranked[i] or not m.cfg.get("project")) and not row]
    if not selected:
        return
    ref, region = m.visual_prompt
    # Keep the full reference for background context. Bound IPC even with 8 MP inputs.
    for start in range(0,len(selected),2):
        indices = selected[start:start+2]
        _, outputs = request("visual_prompt",[ref]+[images[i] for i in indices],region)
        if len(outputs)!=len(indices):
            raise RuntimeError("incomplete visual proposal response")
        engine.stats["yoloe_frames"] += len(indices)
        crops = []
        for i, detections in zip(indices,outputs):
            for x,y,r,b,conf,_ in detections[:3]:
                box = tuple(round(float(v)) for v in (x,y,r,b))
                if not np.isfinite(conf) or conf < m.cfg["confidence"] or min(r-x,b-y)<16:
                    continue
                if any(overlap(box,c[1])>.7 for c in crops if c[0]==i):
                    continue
                crops.append((i,box,float(conf),images[i].crop(box)))
        if not crops:
            continue
        vectors = m.features([c[-1] for c in crops])
        scores = (vectors @ m.reference).cpu().numpy()
        semantics = (vectors @ m.text.T).cpu().numpy()
        cone = m.cls is not None and m.names[m.cls] == "锥桶"
        contrast = (vectors @ m.contrast.T).cpu().numpy() if cone else None
        for j, ((i,box,conf,_),score,concept) in enumerate(zip(crops,scores,semantics)):
            if not np.isfinite(score) or score < m.cfg["similarity"]:
                continue
            if not np.isfinite(concept).all():
                continue
            if m.cls is not None:
                margin = concept[m.cls]-np.delete(concept,m.cls).max()
                if margin < .004:
                    continue
                if cone:
                    x,y,r,b = box
                    if (x<=1 or r>=images[i].width-1 or (0.8<(b-y)/(r-x)<1.6 and margin<.04)
                            or max(contrast[j,:2])<max(contrast[j,2:7])):
                        continue
            rows[i].append(dict(label=m.cfg["reference_label"],score=round(float(score),5),
                                box=box,source="yoloe-11s-seg",visual_support=round(conf,4),
                                expanded=True,priority=False,region=False))
            engine.stats["yoloe_supported"] += 1


def source_box(region, size):
    if not isinstance(region,list) or len(region)!=4 or any(type(v) not in (float,int) for v in region):
        raise ValueError("invalid reference selection")
    x,y,w,h = region
    if not (0 <= x < 1 and 0 <= y < 1 and 0<w<=1 and 0<h<=1 and x+w<=1.000001 and y+h<=1.000001):
        raise ValueError("reference selection outside image")
    width,height = size
    box = [round(width*x),round(height*y),round(width*(x+w)),round(height*(y+h))]
    if min(box[2]-box[0],box[3]-box[1])<32:
        raise ValueError("框选区域过小，请放大选区")
    return box
