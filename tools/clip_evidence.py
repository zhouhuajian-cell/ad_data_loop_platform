"""Independent, frame-level evidence for Clip semantic labels."""
import hashlib
import json
import math
import os
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cached_property

if __package__:
    from . import perception_visual as visual
    from .perception_pipeline import OBJECT_MODEL as COCO_MODEL, SIGN_MODEL, model_identity, valid_detection, resolve_overlaps, representatives
else:
    import perception_visual as visual
    from perception_pipeline import OBJECT_MODEL as COCO_MODEL, SIGN_MODEL, model_identity, valid_detection, resolve_overlaps, representatives
if __package__:
    from . import perception_pipeline as core
    from . import tsr_country
else:
    import perception_pipeline as core
    import tsr_country

OBJECTS = {"person": "行人", "car": "小车", "truck": "大车", "bus": "公交车",
           "bicycle": "两轮车", "motorcycle": "两轮车", "train": "火车",
           "dog": "犬", "cat": "猫", "horse": "马", "sheep": "羊", "cow": "牛", "bird": "鸟",
           "traffic cone": "锥桶", "fire hydrant": "消防栓", "bench": "路边座椅"}
SIGNS = {"speed_limit": "限速", "prohibition": "禁令标志", "warning": "警告标志",
         "mandatory": "指示标志", "guide": "指路标志"}
DIMENSIONS = ("time","weather","scene","road_shape","road_surface","junction","traffic_sign","objects","static_obstacles","events")
EVENT_DIMENSIONS = ("traffic_sign", "objects", "events")
POLICY = "clip-evidence-v2" + ("+"+visual.VERSION if visual.enabled() else "")


def overlap(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2-x1) * max(0, y2-y1)
    aa = (a[2]-a[0])*(a[3]-a[1])
    ba = (b[2]-b[0])*(b[3]-b[1])
    return inter / max(aa+ba-inter, 1e-9)


def center(box):
    return ((box[0]+box[2])/2, (box[1]+box[3])/2)


def revision(path):
    return model_identity(path)


def sign_routes(paths):
    """Resolve only approved V4 routes with unambiguous source paths."""
    release = tsr_country.active_release()
    routes = []
    for path in paths:
        route = None
        if release is not None and path:
            try:
                cc = tsr_country.country(path)
            except ValueError:
                cc = ""
            signed = tsr_country.selected(release, cc) if cc else None
            if (signed is not None and not signed.evaluation
                    and signed.data["routes"].get(cc, {}).get("detector") == "v4"):
                route = (cc, signed.pin)
        routes.append(route)
    return routes


def detection_models(base, routes):
    """Per-Clip cache key, including negative V4 results. Preserve old keys elsewhere."""
    return base + [["tsr-v4", cc, pin] for cc, pin in sorted({r for r in routes if r})]


def sign_decision(hit):
    """Only a front decision can feed automatic coarse-class evidence."""
    if hit.get("simulation_only"):
        return "back"
    # Earlier policies did not grade the sign face.
    return hit.get("decision", "front" if not str(hit.get("sign_policy","")).startswith("tsr-global-4.0-rc2") else "review")


class ClipSigns:
    def __init__(self):
        self.miner = None

    def predict(self, bgr, route):
        from PIL import Image
        if self.miner is None:
            if __package__:
                from . import perception_engine as engine
            else:
                import perception_engine as engine
            self.miner = engine.traffic_sign_miner(dict(expand=False, confidence=.35))
        cc, pin = route
        signed = tsr_country.selected(self.miner.release, cc)
        if signed is None or signed.pin != pin or signed.evaluation:
            raise ValueError("Clip TSR release changed")
        h, w = bgr.shape[:2]
        hits, = self.miner.match([Image.fromarray(bgr[:, :, ::-1])], cc)
        signs = []
        for hit in hits:
            if hit.get("expanded") or hit.get("tsr_release") != pin:
                raise ValueError("unverified Clip TSR result")
            decision = sign_decision(hit)
            if decision not in ("front", "review"):
                continue
            if decision == "review":
                hit = dict(hit, decision="review", priority=False, needs_review=True)
            box = [round(x / scale, 5) for x, scale in zip(hit["box"], (w, h, w, h))]
            signs.append(dict(hit, label=hit["tsr_class"], box=box))
        return signs


def frame_version(path):
    source=str(path).split("/.ad-ref-v1/",1)[0]
    stat=os.stat(source)
    return [stat.st_size,stat.st_mtime_ns]


class Detector:
    def __init__(self, batch=24):
        import cv2
        import torch
        if __package__:
            from .perception_engine import detector as YOLO
        else:
            from perception_engine import detector as YOLO
        from ultralytics.utils import DEFAULT_CFG_DICT
        self.batch = batch
        cv2.setNumThreads(1)
        self.device = 0 if torch.cuda.is_available() else "cpu"
        half = self.device != "cpu"
        self.precision = {"quantize": 16 if half else 32} if "quantize" in DEFAULT_CFG_DICT else {"half":half}
        self.obj = YOLO(COCO_MODEL)
        self.signs = ClipSigns()
        self.models = [revision(COCO_MODEL), revision(SIGN_MODEL)]
        self.workers = ThreadPoolExecutor(max_workers=12)

    def close(self):
        self.workers.shutdown(wait=True)

    @cached_property
    def tsr(self):
        if __package__:
            from .perception_engine import detector
        else:
            from perception_engine import detector
        return detector(SIGN_MODEL)

    @staticmethod
    def read(path):
        import cv2
        import sys
        import numpy as np
        if "/opt/ad_mining" not in sys.path:
            sys.path.append("/opt/ad_mining")
        try:
            import frame_reader
            # Legacy virtual-video references must be resolved by the original reader.
            im = frame_reader.bgr(path) if frame_reader.is_ref(path) else cv2.imread(path)
            return Detector.prepare(im)
        except Exception:
            return None

    @staticmethod
    def prepare(im):
        import cv2
        if im is None or min(im.shape[:2])<30:return None
        h,w=im.shape[:2]
        if max(h,w)>1280:
            scale=1280/max(h,w)
            im=cv2.resize(im,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
        return im

    @classmethod
    def read_versioned(cls,path):
        import cv2
        import numpy as np
        try:
            before=frame_version(path)
            if "/.ad-ref-v1/" in str(path):
                image=cls.read(path)
                digest=hashlib.sha256(image.tobytes()).hexdigest() if image is not None else None
            else:
                with open(path,"rb") as f:raw=f.read()
                digest=hashlib.sha256(raw).hexdigest()
                image=cls.prepare(cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_COLOR))
            after=frame_version(path)
            return (image,before,digest) if before==after else (None,None,None)
        except (OSError,ValueError):
            return None,None,None

    @staticmethod
    def signal_color(image, box):
        import cv2
        import numpy as np
        h,w=image.shape[:2]
        x1,y1,x2,y2=(int(box[0]*w),int(box[1]*h),int(box[2]*w),int(box[3]*h))
        roi=image[max(0,y1):max(y1+1,y2),max(0,x1):max(x1+1,x2)]
        if min(roi.shape[:2])<4:return False
        hsv=cv2.cvtColor(roi,cv2.COLOR_BGR2HSV)
        hue,sat,value=cv2.split(hsv)
        colored=((hue<=12)|(hue>=165)|((hue>=16)&(hue<=38))|((hue>=42)&(hue<=96))) & (sat>=90) & (value>=130)
        frac=float(colored.mean())
        # A localized bright lamp plus darker housing is stronger evidence
        # than a uniformly coloured sign face.
        return .015<=frac<=.55 and float((value<100).mean())>=.10

    @staticmethod
    def appearance(image, box):
        import cv2
        import numpy as np
        h,w=image.shape[:2]
        x1,y1,x2,y2=box
        roi=image[int((y1+.12*(y2-y1))*h):int((y1+.72*(y2-y1))*h),
                  int((x1+.15*(x2-x1))*w):int((x2-.15*(x2-x1))*w)]
        if roi.size<30:return None
        hsv=cv2.cvtColor(roi,cv2.COLOR_BGR2HSV)
        hs=cv2.calcHist([hsv],[0,1],None,[8,4],[0,180,0,256]).ravel()
        val=cv2.calcHist([hsv],[2],None,[8],[0,256]).ravel()
        norm=lambda arr:(arr/max(arr.sum(),1)).tolist()
        return [round(v,4) for v in norm(hs)+norm(val)]

    def _detect(self, model, frames, classes=None):
        args=dict(conf=.25,imgsz=960,device=self.device,verbose=False,batch=len(frames),**self.precision)
        if classes is not None:args["classes"]=classes
        results=model.predict(frames,**args)
        detections=[]
        for image,r in zip(frames,results):
            h,w=r.orig_shape
            items=[]
            for x1,y1,x2,y2,score,cls in r.boxes.data.cpu().tolist():
                if min(x2-x1,y2-y1)<8:
                    continue
                label=r.names[int(cls)]
                box=[round(x1/w,5),round(y1/h,5),round(x2/w,5),round(y2/h,5)]
                det=dict(label=label,score=round(score,3),box=box)
                if label in ("traffic light","signal"):
                    det["lamp"]=self.signal_color(image,box)
                if label in OBJECTS:
                    det["appearance"]=self.appearance(image,box)
                items.append(det)
            detections.append(items)
        return detections

    def run(self, paths, frame_cache=None, cache_paths=None):
        if not paths:
            raise ValueError("Clip 没有帧")
        routes = sign_routes(paths)
        out=[]
        pending=[self.workers.submit(self.read_versioned,p) for p in paths[:self.batch]]
        for i in range(0,len(paths),self.batch):
            group=paths[i:i+self.batch]
            observed=[future.result() for future in pending]
            pending=[self.workers.submit(self.read_versioned,p) for p in paths[i+self.batch:i+2*self.batch]]
            decoded=[image for image,version,digest in observed]
            ok=[j for j,im in enumerate(decoded) if im is not None]
            obj, signs = [], {}
            if ok:
                imgs=[decoded[j] for j in ok]
                obj=self._detect(self.obj,imgs,[0,1,2,3,5,6,7,9,11,14,15,16,17,18,19])
                legacy = [j for j in ok if not routes[i+j]]
                if legacy:
                    signs.update(zip(legacy, self._detect(self.tsr, [decoded[j] for j in legacy])))
                for j in ok:
                    if routes[i+j]:
                        signs[j] = self.signs.predict(decoded[j], routes[i+j])
            actual={j:(obj[k],signs[j]) for k,j in enumerate(ok)}
            for j,path in enumerate(group):
                if j not in actual:
                    out.append(dict(index=i+j,path=path,readable=False,objects=[],signs=[]))
                else:
                    a,b=actual[j]
                    if frame_cache is not None and (cache_paths is None or path in cache_paths):
                        frame_cache[path]=observed[j]
                    import cv2
                    gray=cv2.resize(cv2.cvtColor(decoded[j],cv2.COLOR_BGR2GRAY),(48,27))
                    out.append(dict(index=i+j,path=path,readable=True,objects=a,signs=b,
                                    source_version=observed[j][1],source_sha256=observed[j][2],luma=float(gray.mean()),sky=float(gray[:10].mean()),width=decoded[j].shape[1],height=decoded[j].shape[0]))
                    if visual.enabled():
                        proof = visual.observe(decoded[j])
                        out[-1]["visual_evidence"] = proof
                        for group,kind in ((a,None),(b,"sign")):
                            for det in group:
                                support = visual.corroborate(proof,det["box"],kind or det["label"])
                                if support:
                                    det["visual_support_score"] = support["score"]
        for frame, route in zip(out, routes):
            if route:
                frame["tsr_v4"] = list(route)
        return dict(policy=POLICY,models=detection_models(self.models, routes),frames=out)


def read_matching_frame(frame):
    image,version,digest=Detector.read_versioned(frame["path"])
    if image is None or (frame.get("source_version") and frame["source_version"]!=version) or (frame.get("source_sha256") and frame["source_sha256"]!=digest):
        raise ValueError("Clip 证据源帧不可读或已变更")
    return image


def distinct_frames(frames):
    seen=set()
    unique=[]
    for frame in frames:
        key=frame.get("source_sha256") or frame["path"]
        if key in seen:continue
        seen.add(key)
        unique.append(frame)
    return unique


def tracks(frames, selector):
    """Associate only same-class, spatially continuous detections; gaps remain unknown."""
    active=[]
    finished=[]
    for frame in distinct_frames(frames):
        index=frame["index"]
        candidates=selector(frame)
        expired=[t for t in active if index-t[-1]["frame"]>2]
        finished.extend(expired)
        active=[t for t in active if index-t[-1]["frame"]<=2]
        choices=[]
        for ti,track in enumerate(active):
            last=track[-1]
            for di,det in enumerate(candidates):
                if det.get("track_group",det["label"])!=last.get("track_group",last["label"]):
                    continue
                iou=overlap(last["box"],det["box"])
                c1,c2=center(last["box"]),center(det["box"])
                gap=index-last["frame"]
                pred=c1
                if len(track)>=2:
                    prev=track[-2]
                    pa=center(prev["box"])
                    dt=max(1,last["frame"]-prev["frame"])
                    pred=(c1[0]+(c1[0]-pa[0])*gap/dt,c1[1]+(c1[1]-pa[1])*gap/dt)
                distance=math.hypot(pred[0]-c2[0],pred[1]-c2[1])
                if selector is sign_detections or (last.get("mounted_panel") and det.get("mounted_panel")):
                    # Small roadside signs move outward and grow quickly as the
                    # ego camera passes them. Their boxes need not overlap.
                    h1=last["box"][3]-last["box"][1]
                    h2=det["box"][3]-det["box"][1]
                    w1=last["box"][2]-last["box"][0]
                    w2=det["box"][2]-det["box"][0]
                    if not .45<=h2/max(h1,1e-6)<=2.5 or not .45<=w2/max(w1,1e-6)<=2.5:continue
                    radius=min(.16*gap,max(.035,2.8*max(h1,h2,w1,w2)*gap))
                    if distance<=radius:
                        scale=math.exp(-abs(math.log(max(h2,1e-6)/max(h1,1e-6))))
                        score=.65*max(0,1-distance/radius)+.2*scale+.15*iou
                        choices.append((score,ti,di))
                elif last.get("vehicle") and det.get("vehicle"):
                    # Approaching/passing vehicles grow and move much faster in
                    # normalized image space than static objects; keep same-label
                    # IoU>=.12 / distance<=.18 so a 3-frame truck is not dropped.
                    if iou>=.12 and distance<=.18:
                        choices.append((iou,ti,di))
                elif last.get("appearance") and det.get("appearance"):
                    a,b=last["appearance"],det["appearance"]
                    color=sum(abs(x-y) for x,y in zip(a,b))/4
                    h1=last["box"][3]-last["box"][1]
                    h2=det["box"][3]-det["box"][1]
                    if not .5 <= h2/max(h1,1e-6) <= 2:continue
                    if distance<=.085*gap and (iou>=.1 or color<.38 and distance<=.075*gap):
                        score=.5*max(0,1-distance/(.10*gap))+.25*(1-color)+.25*iou
                        choices.append((score,ti,di))
                elif iou>=.2 and distance<=.10:
                    choices.append((iou,ti,di))
        used_t,used_d=set(),set()
        for _,ti,di in sorted(choices,reverse=True):
            if ti in used_t or di in used_d:continue
            active[ti].append(dict(candidates[di],frame=index))
            used_t.add(ti);used_d.add(di)
        for di,det in enumerate(candidates):
            if di not in used_d:active.append([dict(det,frame=index)])
    finished.extend(active)
    return finished


def object_detections(frame):
    objects=list(filter(valid_detection,frame["objects"]))
    riders=[x for x in objects if x["label"] in ("bicycle","motorcycle") and x["score"]>=.35]
    good=[]
    for d in sorted(objects,key=lambda item:item["score"],reverse=True):
        if d["label"] not in OBJECTS or d["score"]<.45:
            continue
        if d["label"]=="person" and (d.get("visual_rejection") or any(overlap(d["box"],x["box"])>.15 for x in riders)):
            continue
        label=OBJECTS[d["label"]]
        vehicle=label in ("小车","大车","公交车")
        if vehicle and any(x.get("vehicle") and x["label"]!=label and overlap(x["box"],d["box"])>=.65 for x in good):
            continue
        # Keep vehicle labels as separate tracking groups. Grouping car/truck/bus
        # under one "机动车" group merged a car followed by a truck into one
        # mixed track; the 70% class purity gate then returned None and silently
        # dropped both multi-frame vehicles (Southeast Asia objects-unknown bug).
        attributes = {}
        if label == "两轮车":
            x, y, u, v = d["box"]
            attributes["rider_support"] = any(
                p["label"] == "person" and p["score"] >= .4 and
                x <= center(p["box"])[0] <= u and p["box"][1] < y and
                y <= p["box"][3] <= v + (v-y)*.25
                for p in objects)
        good.append(dict(d,label=label,raw_label=d["label"],track_group=label,vehicle=vehicle,**attributes))
    return resolve_overlaps(good,overlap)


OBJECT_POLICY="vehicle-track-observed-v3-fusion"
EVENT_POLICY="road-relative-observed-v2"
SIGN_POLICY="roadside-sign-motion-v5-visible-installation"


def track_label(track):
    counts=Counter(d["label"] for d in track)
    label,n=counts.most_common(1)[0]
    if track[0].get("track_group")!="机动车":return label
    if n<math.ceil(len(track)*.70):return None
    if sum(d["score"] for d in track if d["label"]==label)<.65*sum(d["score"] for d in track):return None
    return label


def sign_detections(frame):
    good=[]
    coco=list(filter(valid_detection,frame["objects"]))
    def on_vehicle(det):
        x1,y1,x2,y2=det["box"]
        for vehicle in coco:
            if vehicle["label"] not in ("car","truck","bus") or vehicle["score"]<.6:continue
            a,b,c,d=vehicle["box"]
            w,h=c-a,d-b
            if w<=0 or h<=0:continue
            cx,cy=(x1+x2)/2,(y1+y2)/2
            left=a if a<=.005 else a+.06*w
            right=c if c>=.995 else c-.06*w
            top=b if b<=.005 else b+.05*h
            bottom=d if d>=.995 else d-.05*h
            if (a-.003<=x1<x2<=c+.003 and b-.003<=y1<y2<=d+.003 and (x2-x1)*(y2-y1)<=.12*w*h and
                left<=cx<=right and top<=cy<=bottom):return True
        return False

    for d in frame["signs"]:
        if sign_decision(d)!="front" or not valid_detection(d) or on_vehicle(d):continue
        label=d["label"]
        if label=="signal":
            # A generic signal from one detector alone is insufficient.
            # A real lamp must show a localized coloured light inside a darker
            # housing; a blue overhead lane sign is not a traffic light.
            if d.get("lamp") and d["score"]>=.40 and any(x["label"]=="traffic light" and x["score"]>=.45 and overlap(x["box"],d["box"])>=.25 for x in coco):
                good.append(dict(d,label="红绿灯"))
        elif label in RAW_SIGN_LABEL and d["score"]>=.45:
            if not any(x["label"]=="traffic light" and x["score"]>=.50 and x.get("lamp") and overlap(x["box"],d["box"])>=.3 for x in coco):
                good.append(dict(d,label=RAW_SIGN_LABEL[label]))
    # Distant signals may be missed by the specialized sign detector. A
    # repeated, high-confidence COCO signal track can support presence alone.
    for d in coco:
        if d["label"]=="traffic light" and on_vehicle(d):continue
        if d.get("blue_lane_panel"):
            if frame.get("tsr_v4"):
                continue
            if not any(overlap(d["box"],x["box"])>=.35 for x in good):
                good.append(dict(d,label="指示标志",visual_panel=True))
            continue
        if d["label"]!="traffic light" or d["score"]<.33:
            continue
        x1,y1,x2,y2=d["box"]
        if (y1+y2)/2>.75 or (y2-y1)<.7*(x2-x1):
            continue
        if any(overlap(d["box"],x["box"])>=.25 for x in good):
            continue
        if any(sign_decision(x)=="front" and x["label"] in SIGNS and x["score"]>=.45 and overlap(d["box"],x["box"])>=.25 for x in frame["signs"]):
            continue
        good.append(dict(d,label="红绿灯",single_model=True))
    return [d for d in resolve_overlaps(good,overlap,exclusive=True) if not d.get("ambiguous")]


RAW_SIGN_LABEL = dict(SIGNS, crosswalk="人行横道类")


def sign_review_candidates(frames):
    """Keep even a single small sign for review, without creating a confirmed track."""
    return [dict(d, frame=f["index"], label=RAW_SIGN_LABEL[d["label"]], decision="review",
                 priority=False, needs_review=True)
            for f in frames for d in f.get("signs", [])
            if sign_decision(d)=="review" and d.get("label") in RAW_SIGN_LABEL and valid_detection(d)]


def raw_sign_evidence(frames):
    """Compatibility entry point; keep only evidence-backed sign tracks."""
    return sign_evidence(frames)


def raw_sign_labels(frames):
    return raw_sign_evidence(frames)[0]


def time_label(frames):
    valid=[f for f in frames if "luma" in f and "sky" in f]
    if len(valid)!=len(frames):return None
    day=sum(f["luma"]>=85 and f["sky"]>=68 for f in valid)
    # Street-lit night frames often average luma 70-80 because headlights and
    # road lamps brighten the lower half, while the top sky strip stays dark.
    # The old <70 gate rejected clear night clips (e.g. Southeast Asia time
    # unknown); sky<70 + luma<80 keeps the dark-sky requirement.
    night=sum(f["luma"]<80 and f["sky"]<70 for f in valid)
    if day/len(valid)>=.85:return "白天"
    if night/len(valid)>=.85:return "夜晚"
    return None


class RoadVerifier:
    """Use the road mask at the tracked target's ground contact, not image displacement alone."""
    def __init__(self):
        import torch
        from transformers import AutoImageProcessor, Mask2FormerForUniversalSegmentation
        self.torch=torch
        self.device="cuda" if not core.service_endpoint() and torch.cuda.is_available() else "cpu"
        path=core.ROAD_MODEL
        self.proc=AutoImageProcessor.from_pretrained(path,local_files_only=True)
        if __package__:
            from .perception_engine import mask_model
        else:
            from perception_engine import mask_model
        self.model=mask_model(path,self.device)
        self.names=self.model.config.id2label
        self.road=[int(i) for i,n in self.names.items() if n.lower() in ("road","service lane","lane marking - general","lane marking - crosswalk")]

    def semantic_masks(self, images):
        import cv2
        result=[]
        for i in range(0,len(images),3):
            rgb=[cv2.cvtColor(cv2.resize(image,(640,360),interpolation=cv2.INTER_AREA),cv2.COLOR_BGR2RGB) for image in images[i:i+3]]
            with self.torch.inference_mode():
                inputs=self.proc(images=rgb,return_tensors="pt").to(self.device)
                output=self.model(**inputs)
                masks=self.proc.post_process_semantic_segmentation(output,target_sizes=[(360,640)]*len(rgb))
            result.extend(sem.cpu().numpy() for sem in masks)
        return result

    def masks(self, images):
        import numpy as np
        return [np.isin(sem,self.road) for sem in self.semantic_masks(images)]

    @staticmethod
    def road_position(mask, box):
        import numpy as np
        h,w=mask.shape
        # Probe immediately below the feet; the object itself can occlude road.
        y=int(box[3]*h)+4
        x=(box[0]+box[2])*w/2
        if not (30<y<h-15):return None
        band=mask[y-5:y+6].mean(axis=0)>.5
        indices=np.flatnonzero(band)
        if len(indices)<w*.12:return None
        left,right=int(indices.min()),int(indices.max())
        if right-left< w*.12:return None
        width=right-left
        if len(indices)/width<.45:return None
        return (x-left)/width

    def crossing(self,evidence):
        import numpy as np
        ts=tracks(evidence["frames"],object_detections)
        checks=[]
        cache={}
        for track in ts:
            label=track[0]["label"]
            if label not in ("行人","两轮车") or len(track)<5:continue
            raw_classes=Counter(d.get("raw_label") for d in track)
            if label=="两轮车" and max(raw_classes["bicycle"],raw_classes["motorcycle"])<math.ceil(len(track)*.70):continue
            if track[-1]["frame"]-track[0]["frame"]<4:continue
            xs=[center(d["box"])[0] for d in track]
            if max(xs)-min(xs)<.10:continue
            ids=sorted(set(round(i*(len(track)-1)/5) for i in range(6)))
            chosen=[track[i] for i in ids]
            frames=[evidence["frames"][d["frame"]] for d in chosen]
            missing=[f for f in frames if f["index"] not in cache]
            images=[read_matching_frame(f) for f in missing]
            if any(im is None for im in images):continue
            if images:
                cache.update((f["index"],mask) for f,mask in zip(missing,self.masks(images)))
            masks=[cache[f["index"]] for f in frames]
            positions=[self.road_position(mask,d["box"]) for mask,d in zip(masks,chosen)]
            if any(x is None for x in positions):continue
            start,end=positions[0],positions[-1]
            # A full or partial road crossing needs a real transition from a
            # roadside region into the carriageway or from one side to another.
            direction=1 if end>start else -1
            span=abs(end-start)
            monotonic=sum((b-a)*direction>=-.12 for a,b in zip(positions,positions[1:]))
            entered=(start<=.12 and end>=.42) or (start>=.88 and end<=.58)
            exited=(end<=.12 and start>=.42) or (end>=.88 and start<=.58)
            on_road=sum(.1<x<.9 for x in positions)
            if span>=.42 and monotonic>=4 and on_road>=2 and (entered or exited):
                event=dict(frames=[d["frame"] for d in chosen],positions=[round(x,3) for x in positions],
                           boxes=[d["box"] for d in chosen],direction=direction,source_classes=dict(raw_classes))
                observed=observed_crossing_label(event)
                if observed:checks.append(dict(event,label=observed))
        return checks


def observed_crossing_label(proof):
    """Name the actually observed motion interval, including partial crossings."""
    positions=proof.get("positions",[])
    classes=Counter(proof.get("source_classes",{}))
    if len(positions)<5 or not classes:return None
    raw,n=classes.most_common(1)[0]
    if n<math.ceil(sum(classes.values())*.70):return None
    subject={"person":"行人","bicycle":"非机动车","motorcycle":"摩托车"}.get(raw)
    if not subject:return None
    start,end=positions[0],positions[-1]
    if (start<=.15 and end>=.85) or (start>=.85 and end<=.15):return subject+"横穿"
    # Entering / leaving the lane is the same crossing event family as a full crossing.
    if raw=="person":return "行人横穿"
    if raw=="bicycle":return "非机动车横穿"
    if raw=="motorcycle":return None
    if (start<=.12 and end>=.42) or (start>=.88 and end<=.58):return subject+"进入车道"
    if (end<=.12 and start>=.42) or (end>=.88 and start<=.58):return subject+"离开车道"
    return None


def refine_event_proof(summary):
    """Relabel existing physical evidence without inventing or rerunning tracks."""
    if summary.get("event_policy")==EVENT_POLICY:return False
    current=summary.get("proof",{}).get("events",{})
    new={}
    for label,entries in current.items():
        for entry in entries:
            found=observed_crossing_label(entry) if label in ("行人横穿","非机动车横穿","摩托车横穿") else label
            if found:new.setdefault(found,[]).append(dict(entry,label=found))
    summary.setdefault("proof",{})["events"]=new
    summary["confirmed"]["events"]=sorted(new)
    summary["event_policy"]=EVENT_POLICY
    return True


def sign_evidence(frames):
    proof={}
    for track in tracks(frames,sign_detections):
        label=track[0]["label"]
        peak=max(d["score"] for d in track)
        mean=sum(d["score"] for d in track)/len(track)
        if label=="红绿灯" and all(d.get("single_model") for d in track):
            lamp_count=sum(bool(d.get("lamp")) for d in track)
            strong=len(track)>=3 and peak>=.70 and lamp_count>=2
            visible_lamp=len(track)>=4 and peak>=.45 and mean>=.35 and lamp_count>=3 and lamp_count/len(track)>=.35
            if not (strong or visible_lamp):continue
        elif label=="指示标志" and sum(bool(d.get("visual_panel")) for d in track)>=3:
            if peak<.35:continue
        elif len(track)<2 and not (label!="红绿灯" and peak>=.82):
            continue
        elif label!="红绿灯" and len(track)>=2:
            if len(track)==2 and (peak<.70 or mean<.60):continue
            if len(track)>=3 and (peak<.60 or mean<.50):continue
        proof.setdefault(label,[]).append(dict(frames=[d["frame"] for d in track],max_conf=peak,
                      scores=[d["score"] for d in track],class_votes=dict(Counter(d["label"] for d in track)),
                      boxes=[d["box"] for d in track]))
    confirmed=sorted(proof)
    return confirmed,proof


def summarize(evidence, proposed=None, road_verifier=None):
    if __package__:
        from .perception_engine import candidates
    else:
        from perception_engine import candidates
    frames=evidence["frames"]
    read_count=sum(f["readable"] for f in frames)
    if not frames or read_count!=len(frames):
        raise ValueError("Clip 原始帧不完整，不能核验全部标签")
    object_tracks=tracks(frames,object_detections)
    confirmed={}
    proof={}
    object_proof={}
    for track in object_tracks:
        label=track_label(track)
        if label is None:continue
        class_votes=dict(Counter(d["label"] for d in track))
        selected=[d for d in track if d["label"]==label]
        if len(selected)<2 and selected[0]["score"]<.82:
            continue
        if label in ("火车","犬","猫","马","羊","牛","鸟","消防栓","路边座椅") and (len(selected)<3 or max(d["score"] for d in selected)<.75 or sum(d["score"] for d in selected)/len(selected)<.60):
            continue
        object_proof.setdefault(label,[]).append(dict(frames=[d["frame"] for d in selected],
                           max_conf=max(d["score"] for d in selected),scores=[d["score"] for d in selected],
                           class_votes=class_votes,boxes=[d["box"] for d in selected]))
    static_labels={"锥桶","消防栓","路边座椅","路桩","路侧固定设施"}
    confirmed["static_obstacles"]=sorted(set(object_proof)&static_labels)
    confirmed["objects"]=sorted(set(object_proof)-static_labels)
    if object_proof:proof["objects"]=object_proof
    confirmed["traffic_sign"],sign_proof=sign_evidence(frames)
    if sign_proof:
        proof["traffic_sign"]=sign_proof
    # Image-plane motion cannot establish a pedestrian crossing a road without
    # road boundaries and ego-motion compensation. Preserve candidates for review.
    motion=[]
    for track in object_tracks:
        label=track_label(track)
        if len(track)<4 or label not in ("行人","两轮车","小车","大车","公交车"):continue
        x0,y0=center(track[0]["box"]);x1,y1=center(track[-1]["box"])
        dx=x1-x0
        if abs(dx)>=.10:
            motion.append(dict(label=label,frames=[d["frame"] for d in track],
                               dx=round(dx,4),dy=round(y1-y0,4),boxes=[d["box"] for d in track]))
    crossing_proof=road_verifier.crossing(evidence) if road_verifier else []
    confirmed["events"]=sorted({x["label"] for x in crossing_proof})
    if crossing_proof:proof["events"]={label:[x for x in crossing_proof if x["label"]==label] for label in confirmed["events"]}
    t=time_label(distinct_frames(frames))
    if t:
        confirmed["time"]=[t]
        proof["time"]={t:dict(frame_metrics=[dict(frame=f["index"],luma=f["luma"],sky=f["sky"]) for f in frames])}
    else:confirmed["time"]=[]
    for dim in ("weather","scene","road_shape","road_surface","junction"):
        confirmed[dim]=[]
    proposed=proposed or {}
    pending={dim:sorted(set(proposed.get(dim,[]))-set(confirmed[dim])) for dim in DIMENSIONS}
    reviews=sign_review_candidates(frames)
    if reviews:
        pending["traffic_sign"]=sorted((set(pending["traffic_sign"]) | {r["label"] for r in reviews})
                                       - set(confirmed["traffic_sign"]))
    return dict(policy=evidence["policy"],fusion_policy="clip-target-fusion-v1",selection_policy="observed-v5",
                scenario_candidates=candidates(object_tracks, t),
                speed_bump_candidates=[dict(frame=f["index"], **hit) for f in frames
                                       for hit in f.get("speed_bumps", {}).get("candidates", [])],
                keyframes=dict(objects=representatives(object_tracks),signs=representatives(tracks(frames,sign_detections))),negative_checks=dict(
                plausible_sign=sum(sign_decision(d)=="review" or (sign_decision(d)=="front" and d.get("score",0)>=.40)
                                   for f in frames for d in f.get("signs",[]))+
                    sum(d.get("label")=="traffic light" and d.get("score",0)>=.33 and bool(d.get("lamp")) for f in frames for d in f.get("objects",[]))),
                object_policy=OBJECT_POLICY,sign_policy=SIGN_POLICY,event_policy=EVENT_POLICY,models=evidence["models"],frames=read_count,unique_frames=len(distinct_frames(frames)),
                confirmed=confirmed,pending=pending,proof=proof,motion_candidates=motion)


def detector_prompt(evidence, sample_indices):
    result={}
    for f in evidence["frames"]:
        if f["index"] not in sample_indices:continue
        tags=Counter(x["label"] for x in object_detections(f)+sign_detections(f))
        result[f["path"]]="、".join(f"{name}×{count}" for name,count in sorted(tags.items())) or "无可信检测"
    return result

CONTEXT_DIMS = ("weather","scene","road_shape","road_surface","junction")


# Use visual descriptions instead of bare category names. An explicit
# unknown option avoids requiring a positive prediction for every dimension.
CONTEXT_LABELS = {
    "weather": {
        "晴天": "clear daylight blue sky and distinct sunlight or cast shadows",
        "阴天": "an outdoor road beneath a gray overcast cloudy sky",
        "雨天": "visible falling rain, water droplets on the windshield or spray from traffic",
        "雪天": "falling snow or visibly snow covered outdoor surroundings",
        "雾天": "mist or fog visibly obscuring the distant road and landscape",
        "unknown": "weather cannot be determined because sky or surroundings are dark or obscured",
    },
    "scene": {
        "城市道路": "street through dense urban buildings, shops, sidewalks and city blocks",
        "城市快速路": "urban multilane expressway with barriers and grade separated traffic",
        "停车场": "parking lot with parked cars in marked bays and low speed access aisles",
        "地下停车场": "enclosed underground parking garage with concrete ceiling and parking bays",
        "地面停车场": "outdoor surface parking lot with rows of cars in marked parking bays",
        "收费站": "highway toll booths and toll plaza lanes",
        "ETC通道": "electronic toll collection lane at a toll station",
        "服务区": "motorway rest stop with service area buildings and parking",
        "加油站": "gas station with fuel pumps and canopy",
        "充电站": "electric vehicle charging station with visible charging equipment",
        "小区": "residential apartment compound with access roads and housing",
        "园区": "industrial or campus complex with internal roads and buildings",
        "学校": "school campus or recognizable school entrance",
        "医院": "recognizable hospital entrance or medical facility",
        "商场周边": "shopping mall frontage and surrounding commercial access road",
        "隧道": "driving inside an enclosed road tunnel with walls and overhead ceiling",
        "桥梁": "driving on a bridge deck with visible bridge railings or structure",
        "高架": "elevated urban roadway with parapets above surrounding streets",
        "匝道": "curving highway entrance or exit ramp separated from the main roadway",
        "施工区域": "road construction work zone with barriers and construction equipment",
        "乡村道路": "rural road through open countryside with fields trees and scattered buildings",
        "高速公路": "controlled access motorway with divided carriageways and roadside barriers",
        "unknown": "ordinary roadway with insufficient distinctive surroundings to identify the type",
    },
    "road_shape": {
        "直路": "road lane boundaries and road edges extend straight towards the horizon",
        "弯道": "roadway visibly curves left or right with curving lane boundaries and road edges",
        "unknown": "nearby traffic or poor visibility obscures the roadway geometry",
    },
    "road_surface": {
        "干燥路面": "dry matte asphalt with no wet sheen in the visible near roadway",
        "湿滑路面": "wet dark asphalt with visible reflection and glossy water sheen",
        "积水": "standing puddles or pooled water visibly covering part of the roadway",
        "积雪": "snow or slush visibly covering the driving surface",
        "unknown": "road surface condition cannot be seen clearly because of darkness or occlusion",
    },
    "junction": {
        "无路口": "continuous roadway with no visible intersecting roads",
        "十字路口": "four-way road intersection with through roads joining on both sides",
        "T型路口": "three-way road junction where one road ends at another road",
        "环岛": "roundabout with a central island and circulating roadway",
        "汇入口": "roadway merge where a connecting traffic lane joins the main road",
        "分流区": "roadway diverge where a connecting traffic lane exits the main road",
        "unknown": "road connections are not visible or the road layout is ambiguous",
    },
}


QUALITY_VERSION = "nine-v1"
STATES = ("verified", "weak", "none", "confident", "pending", "conflict", "unknown")
EXCLUSIVE = {
    "time": [("白天", "夜晚")],
    "weather": [("晴天", "阴天")],
    "road_shape": [("直路", "弯道")],
    "road_surface": [("干燥路面", x) for x in ("湿滑路面", "积水", "积雪")],
    "junction": [("无路口", x) for x in tuple(CONTEXT_LABELS["junction"])+("路口",) if x not in ("无路口", "unknown")],
}


def stable_vote(run, dim):
    rows = run.get("scores", {}).get(dim, [])
    if not rows:
        return None
    label, n = Counter(r["label"] for r in rows).most_common(1)[0]
    margins = [r["margin"] for r in rows if r["label"] == label]
    if label != "unknown" and n >= max(2, math.ceil(len(rows)*.60)) and sum(margins)/n >= .004:
        return label


def quality(tags, confirmed, summary, context):
    result = {}
    runs = context.get("runs", [])
    for dim in DIMENSIONS:
        old = set(tags.get(dim, [])) - {"unknown", "", "未知"}
        votes = {r["model"]: v for r in runs if r.get("model") and (v := stable_vote(r, dim))}
        dual = len(votes) == 2 and len(set(votes.values())) == 1
        model = set(context.get("candidate", {}).get(dim, [])) | set(votes.values())
        model.update(context.get("geometry",{}).get("proposals",{}).get(dim,[]))
        model -= {"unknown", "", "未知"}
        manual = dim in summary.get("manual", {})
        verified = set(confirmed.get(dim, [])) - {"unknown", "", "未知"}
        resolved=context.get("resolved_conflicts",{}).get(dim,{})
        weak = set() if manual else set(context.get("weak_tags",{}).get(dim,[])) - verified - set(resolved)
        no_label=dim in context.get("no_label",{}) and not verified and not weak
        diagnostic=set() if manual else (old | model) - verified - weak - set(resolved)
        completed=bool(context.get("completion_policy"))
        pending=set() if completed or no_label else diagnostic
        pairs = [pair for pair in EXCLUSIVE.get(dim, []) if set(pair) <= (pending | verified | weak)]
        model_conflicts=[pair for pair in EXCLUSIVE.get(dim,[]) if set(pair) <= (diagnostic | verified | weak) and pair not in pairs]
        # Agreement is not calibration. No dimension has a validated calibration profile yet.
        state = ("verified" if manual else "weak" if weak and not verified else "conflict" if pairs else "verified" if verified
                 else "none" if no_label else "pending" if pending else "unknown")
        result[dim] = dict(state=state, verified=sorted(verified), weak=sorted(weak), pending=sorted(pending),
                           old=sorted(old), model=sorted(model), diagnostic_candidates=sorted(diagnostic), model_conflicts=model_conflicts, votes=votes, dual=dual,
                           old_match=bool(old & model), conflicts=pairs, resolved_conflicts=resolved, manual=manual,
                           source="manual" if manual else "context_proof" if dim in context.get("proof", {})
                           else "detection" if verified else None)
    return result


def aggregate_context(runs):
    """Use independent temporal majorities, without compulsory categories."""
    candidate={}
    for dim in CONTEXT_DIMS:
        votes=[stable_vote(run,dim) for run in runs]
        candidate[dim]=[votes[0]] if len(votes)==2 and votes[0] and votes[0]==votes[1] else []
    return candidate


def context_images(frames,indices,cache,executor=None):
    missing=[i for i in indices if i not in cache]
    if missing:
        source=[frames[i] for i in missing]
        images=list(executor.map(read_matching_frame,source)) if executor else [read_matching_frame(f) for f in source]
        cache.update(zip(missing,images))
    return [cache[i] for i in indices]


def context_masks(segmenter,indices,images,cache):
    missing=[(i,image) for i,image in zip(indices,images) if i not in cache]
    if missing:
        cache.update((i,mask) for (i,_),mask in zip(missing,segmenter.semantic_masks([im for _,im in missing])))
    return [cache[i] for i in indices]


def corroborate_context(segmenter, evidence, candidate, frame_cache=None, mask_cache=None, executor=None):
    """Confirm only semantics with a direct, independently measurable cue."""
    import cv2
    import numpy as np
    tunnel="隧道" in candidate.get("scene",[])
    sunny="晴天" in candidate.get("weather",[])
    if not (tunnel or sunny):return {},{}
    frames=evidence["frames"]
    unique=[frame["index"] for frame in distinct_frames(frames)]
    indices=sorted(set(unique[round(i*(len(unique)-1)/2)] for i in range(3)))
    images=context_images(frames,indices,frame_cache if frame_cache is not None else {},executor)
    if any(im is None for im in images):return {},{}
    masks=context_masks(segmenter,indices,images,mask_cache if mask_cache is not None else {})
    tunnel_id=int(next(i for i,label in segmenter.names.items() if label.lower()=="tunnel"))
    sky_id=int(next(i for i,label in segmenter.names.items() if label.lower()=="sky"))
    proof={}
    verified={}
    if tunnel:
        fractions=[round(float((mask==tunnel_id).mean()),4) for mask in masks]
        if len(fractions)>=2 and sum(x>=.15 for x in fractions)>=2:
            verified["scene"]=["隧道"]
            proof["scene"]=dict(label="隧道",frames=indices,tunnel_fraction=fractions)
    if sunny:
        measures=[]
        for image,mask in zip(images,masks):
            hsv=cv2.cvtColor(cv2.resize(image,(640,360)),cv2.COLOR_BGR2HSV)
            sky=mask==sky_id
            blue=sky & (hsv[:,:,0]>=85) & (hsv[:,:,0]<=130) & (hsv[:,:,1]>=60) & (hsv[:,:,2]>=100)
            measures.append(dict(sky=round(float(sky.mean()),4),blue=round(float(blue.sum()/max(1,sky.sum())),4)))
        if len(measures)>=2 and sum(x["sky"]>=.08 and x["blue"]>=.60 for x in measures)>=2:
            verified["weather"]=["晴天"]
            proof["weather"]=dict(label="晴天",frames=indices,measures=measures)
    return verified,proof


def lane_pair_geometry(lane):
    """Fit the nearest two continuous lane marks over the visible road."""
    import numpy as np
    pairs=[]
    for y in range(150,290,8):
        xs=np.flatnonzero(lane[y-3:y+4].mean(axis=0)>.23)
        chunks=np.split(xs,np.flatnonzero(np.diff(xs)>5)+1)
        centers=[float(np.median(a)) for a in chunks if len(a)>=2]
        left=[x for x in centers if 30<x<315]
        right=[x for x in centers if 325<x<610]
        if left and right:pairs.append((y,max(left),min(right)))
    if len(pairs)<9:return None
    y,left,right=np.array(pairs).T
    if y[-1]-y[0]<80 or not 90<float((right-left).mean())<230:return None
    def fit(x):
        model=np.polyfit(y,x,2)
        residual=float(abs(x-np.polyval(model,y)).mean())
        return (float(model[0]*10000),residual)
    a,b=fit(left),fit(right)
    if max(a[1],b[1])>2.2:return None
    return dict(left=round(a[0],2),right=round(b[0],2),residual=round(max(a[1],b[1]),2),rows=len(y))


def road_observation(image, mask, ids):
    """Measurements at the segmenter's 640x360 resolution, excluding the hood."""
    import cv2
    import numpy as np
    road = mask == ids["road"]
    lane = mask == ids["lane marking - general"]
    sky = mask == ids["sky"]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    near = road.copy()
    near[:198] = False
    near[292:] = False
    near[:, :120] = near[:, 520:] = False
    near = cv2.erode(near.astype("uint8"), np.ones((5, 5), "uint8")).astype(bool)
    # Long converging paint edges give a geometric cue independent of text scores.
    edges = cv2.Canny(lane.astype("uint8") * 255, 50, 100)
    edges[:170] = edges[300:] = 0
    lines = cv2.HoughLinesP(edges, 1, np.pi/180, 22, minLineLength=46, maxLineGap=8)
    left, right = [], []
    for x,y,u,v in (() if lines is None else lines.reshape(-1,4)):
        if abs(v-y)<32:
            continue
        slope = (u-x)/(v-y)
        if .24 < abs(slope) < 2.8:
            (left if slope<0 else right).append((slope,x-slope*y))
    converges = False
    for m,b in left:
        for n,c in right:
            horizon = (b-c)/(n-m)
            if 100<horizon<216 and 240<m*horizon+b<400 and 80<(n-m)*(275-horizon)<510:
                converges = True
    # A sweeping dark wiper is a direct visual rain cue. Ignore the hood and
    # vertical poles; require a long diagonal blade spanning the near road.
    dark_edges=cv2.Canny((gray<44).astype("uint8")*255,50,100)
    dark_edges[:90]=0;dark_edges[320:]=0
    blades=cv2.HoughLinesP(dark_edges,1,np.pi/180,35,minLineLength=110,maxLineGap=12)
    wiper=False
    for x,y,u,v in (() if blades is None else blades.reshape(-1,4)):
        dx,dy=abs(u-x),abs(v-y)
        if min(y,v)<210 and max(y,v)>245 and dx>45 and dy>40 and .28<dx/max(1,dy)<5:
            wiper=True
            break
    connected = road | lane | (mask == ids["lane marking - crosswalk"]) | (mask == ids.get("crosswalk - plain",-1))
    across = connected[170:250].reshape(8,10,640).mean(axis=1)
    corridor=connected[145:255].reshape(11,10,640).mean(axis=1)
    arms=float((np.minimum(corridor[:,:160].mean(axis=1),corridor[:,480:].mean(axis=1))*(corridor[:,160:480].mean(axis=1)>.35)).max())
    boundaries=np.isin(mask,[ids.get(n,-1) for n in ("fence","guard rail","barrier","wall","mountain","vegetation")])
    side_left=float(boundaries[145:260,:160].mean())
    side_right=float(boundaries[145:260,480:].mean())
    return dict(straight=converges, lane_pair=lane_pair_geometry(lane), junction_arms=arms,
                boundary_left=side_left,boundary_right=side_right, building=float((mask==ids["building"]).mean()),
                vegetation=float((mask==ids.get("vegetation",-1)).mean()),
                parking=float((mask==ids.get("parking",-1)).mean()),
                guardrail_fraction=float((mask==ids.get("guard rail",-1)).mean()),
                barrier_fraction=float((mask==ids.get("barrier",-1)).mean()),
                road=float(road.mean()), road_luma=float(np.median(gray[near])) if near.any() else None,wiper=wiper,sky_value=float(np.median(hsv[:,:,2][sky])) if sky.any() else None,
                sky_blue=float((sky & (hsv[:,:,0]>=85) & (hsv[:,:,0]<=130) &
                    (hsv[:,:,1]>=60) & (hsv[:,:,2]>=100)).sum()/max(1,sky.sum())),
                sidewalk=float((mask==ids["sidewalk"]).mean()),
                signal=int((mask==ids["traffic light"]).sum()),
                crosswalk=int((mask==ids["lane marking - crosswalk"]).sum()),
                lateral=bool((across.mean(axis=1)>.83).any()),
                sky=float(sky.mean()), gray_sky=float((sky & (hsv[:,:,1]<35) &
                    (hsv[:,:,2]>105)).sum()/max(1,sky.sum())),
                road_pixels=int(near.sum()), texture=float(np.median(np.abs(
                    cv2.Laplacian(gray,cv2.CV_32F)[near]))) if near.any() else None)


def shadow_context(context, observations, daylight):
    """Experimental positive proposals only; never merged into production verified tags."""
    runs = context.get("runs", [])
    if len(runs)!=2 or len({r.get("model") for r in runs if r.get("model")})!=2:
        raise ValueError("需要两个独立模型的逐帧分数")
    if len(observations)!=5 or len({o["frame"] for o in observations})!=5:
        raise ValueError("需要五帧独立观测")
    proposals = {}
    def count(pred):
        return sum(bool(pred(o)) for o in observations)
    def votes(dim):
        return [stable_vote(r,dim) for r in runs]
    if "城市道路" in votes("scene") and count(lambda o:o["building"]>.065 and
            (o["sidewalk"]>.006 or o["building"]>.25))>=3:
        proposals["scene"]=["城市道路"]
    if count(lambda o:o["straight"])>=3 and votes("road_shape")!=["弯道","弯道"]:
        proposals["road_shape"]=["直路"]
    if daylight and "阴天" in votes("weather") and "雨天" not in votes("weather") and count(
            lambda o:o["sky"]>.045 and o["gray_sky"]>.8)>=4:
        proposals["weather"]=["阴天"]
    # Compare surface classes within each model; raw cosine scales are not comparable.
    ranks=[]
    for run in runs:
        rows=run["scores"]["road_surface"]
        labels=[next((v["label"] for v in row["top"] if v["label"]!="unknown"),None) for row in rows]
        ranks.append(Counter(labels))
    if daylight and count(lambda o:o["road_pixels"]>=4500)>=4:
        if all(r["干燥路面"]>=6 for r in ranks) and count(lambda o:(o["texture"] or 0)>=3)>=4 and "雨天" not in votes("weather"):
            proposals["road_surface"]=["干燥路面"]
        elif all(r["湿滑路面"]+r["积水"]>=6 for r in ranks) and (
                votes("weather")==["雨天","雨天"] or count(
                lambda o:o["texture"] is not None and o["texture"]<=2)>=4):
            proposals["road_surface"]=["湿滑路面"]
            if votes("weather")==["雨天","雨天"] and count(lambda o:o["gray_sky"]>.8)>=4:
                proposals["weather"]=["雨天"]
    if "十字路口" in votes("junction") and count(lambda o:o["lateral"]) and count(
            lambda o:o["signal"]>=60)>=2 and count(lambda o:o["crosswalk"]>=500):
        proposals["junction"]=["十字路口"]
    return dict(policy="clip-context-geometry-shadow-v1",proposals=proposals,observations=observations)


def verify_context_geometry(context,geometry,confirmed):
    """Promote only measured contextual cues, never a bare model default."""
    observations=geometry.get("observations",[])
    if len(observations)!=5:return {},{}
    proposals=geometry.get("proposals",{})
    runs=context.get("runs",[])
    verified={}
    proof={}
    def votes(dim):return [stable_vote(r,dim) for r in runs]
    def count(predicate):return sum(bool(predicate(o)) for o in observations)
    def accept(dim,label,method):
        verified[dim]=[label]
        proof[dim]=dict(label=label,method=method,frames=[o["frame"] for o in observations],
                        measurements=observations,model_votes=votes(dim) if dim in CONTEXT_DIMS else [])
    if not confirmed.get("time") and not set(context.get("agreed",{}).get("scene",[])) & {"隧道","地下停车场"}:
        if count(lambda o:o["sky"]>=.08 and (o["sky_value"] or 0)>=165 and (o["road_luma"] or 0)>=90)>=4 and any(v in ("晴天","阴天","雨天") for v in votes("weather")):
            accept("time","白天","连续可见天空亮度")
    daylight=confirmed.get("time")==["白天"] or verified.get("time")==["白天"]
    if daylight and votes("weather")==["晴天","晴天"] and count(lambda o:o["sky"]>=.08 and o["sky_blue"]>=.35)>=3:
        accept("weather","晴天","双模型及连续蓝天区域")
    overcast=count(lambda o:o["sky"]>=.09 and o["gray_sky"]>=.90 and o["sky_blue"]<=.05)>=4
    surface_votes=[]
    rain_frames=[]
    for run in runs:
        surface=[next((v["label"] for v in row["top"] if v["label"]!="unknown"),None) for row in run["scores"]["road_surface"]]
        surface_votes.append(sum(v in ("湿滑路面","积水") for v in surface))
        rain_frames.append(sum(row["label"]=="雨天" for row in run["scores"]["weather"]))
    rain_evidence=daylight and overcast and len(rain_frames)==2 and min(rain_frames)>=3 and max(rain_frames)>=5 and max(surface_votes)>=6 and count(lambda o:o["wiper"])>=1
    if rain_evidence:
        accept("weather","雨天","双模型雨天、实际雨刷和灰色天空")
    elif daylight and overcast and "阴天" in votes("weather") and "雨天" not in votes("weather") and max(rain_frames,default=0)<4:
        accept("weather","阴天","天空分割及连续灰色云层")
    # Distinguish visible mixed cloud cover from clear or uniformly gray skies.
    mixed_cloud=daylight and any(v in ("晴天","阴天") for v in votes("weather")) and max(rain_frames,default=0)==0 and count(
            lambda o:o["sky"]>=.12 and .12<=o["sky_blue"]<=.60 and .25<=o["gray_sky"]<=.80)>=4
    if mixed_cloud:
        accept("weather","晴天","连续天空中同时可见蓝天和云层")
    if daylight and "干燥路面" in proposals.get("road_surface",[]) and not set(votes("weather")) & {"雨天"}:
        accept("road_surface","干燥路面","五帧路面分割及干燥纹理")
    if (rain_evidence and min(surface_votes)>=3) or (daylight and "湿滑路面" in proposals.get("road_surface",[]) and all(v in ("湿滑路面","积水") for v in votes("road_surface"))):
        accept("road_surface","湿滑路面","双模型湿路面及实际路面分割")
    if votes("scene")==["城市道路","城市道路"] and count(lambda o:o["road_pixels"]>=4500 and (o["building"]>=.045 or o["building"]>=.008 and o["sidewalk"]>=.012))>=4:
        accept("scene","城市道路","双模型场景及连续建筑、道路分割")
    elif "乡村道路" in votes("scene") and all(v in ("乡村道路",None,"unknown") for v in votes("scene")) and count(
            lambda o:o["vegetation"]>=.16 and o["building"]<=.10 and o["road"]>=.12 and o["parking"]<=.025)>=4:
        accept("scene","乡村道路","实际道路、植被和建筑分割")
    if "直路" in proposals.get("road_shape",[]) and votes("road_shape")==["直路","直路"] and count(lambda o:o["straight"])>=4:
        accept("road_shape","直路","双模型及连续车道边界几何")
    # Strong measured features supplement abstaining text classifiers. Preserve
    # conflicting specialized scenes and genuinely obscured conditions.
    if daylight and "晴天" in votes("weather") and "雨天" not in votes("weather") and max(rain_frames,default=0)<2 and count(
            lambda o:o["sky"]>=.12 and o["sky_blue"]>=.08)>=4:
        if "weather" not in verified:
            accept("weather","晴天","可见蓝天与连续晴天模型证据")
    if daylight and "阴天" in votes("weather") and max(rain_frames,default=0)<2 and max(surface_votes,default=0)<=2 and count(
            lambda o:o["sky"]>=.045 and o["gray_sky"]>=.92 and o["sky_blue"]<=.025)>=4:
        if "weather" not in verified:
            accept("weather","阴天","连续灰白天空及阴天模型证据")
    if "scene" not in verified and "城市道路" in votes("scene") and all(v in ("城市道路",None) for v in votes("scene")) and count(
            lambda o:o["road_pixels"]>=4500 and o["building"]>=.14 and o["sidewalk"]>=.008)>=4:
        accept("scene","城市道路","连续街道、建筑与人行道分割")
    if "scene" not in verified and "乡村道路" in votes("scene") and count(
            lambda o:o["vegetation"]>=.32 and o["building"]<=.025 and o["sky"]>=.04 and o["road"]>=.12 and o["parking"]<=.025)>=4:
        accept("scene","乡村道路","开放道路与连续植被分割")
    scene_ranks=[]
    for run in runs:
        scene_ranks.append(Counter(next((v["label"] for v in row["top"] if v["label"]!="unknown"),None)
                                   for row in run["scores"]["scene"]))
    if "scene" not in verified and len(scene_ranks)==2 and max(r["城市道路"] for r in scene_ranks)>=5 and count(
            lambda o:o["road_pixels"]>=6000 and o["building"]>=.05 and o["sidewalk"]>=.004)>=4:
        accept("scene","城市道路","连续城市路网及建筑人行道证据")
    if "scene" not in verified and len(scene_ranks)==2 and max(r["乡村道路"] for r in scene_ranks)>=5 and count(
            lambda o:o["vegetation"]>=.34 and o["building"]<=.02 and o["sky"]>=.04 and o["road"]>=.09 and o["sidewalk"]<=.006)>=4:
        accept("scene","乡村道路","连续开放乡间景观与道路证据")
    dry_frames=[]
    for run in runs:
        dry_frames.append(sum(next((v["label"] for v in row["top"] if v["label"]!="unknown"),None)=="干燥路面" for row in run["scores"]["road_surface"]))
    if "road_surface" not in verified and daylight and len(dry_frames)==2 and min(dry_frames)>=8 and max(rain_frames,default=0)==0 and count(
            lambda o:o["road_pixels"]>=7000 and (o["road_luma"] or 0)>=70)>=4:
        accept("road_surface","干燥路面","双模型所有采样帧干燥及可见路面")
    pairs=[o.get("lane_pair") for o in observations if o.get("lane_pair")]
    def curve(p):
        a,b=p["left"],p["right"]
        return abs(a)>=20 and abs(b)>=20 and a*b>0
    curving=[p for p in pairs if curve(p)]
    # A clip containing a sustained curve must not be labeled as straight, even
    # when the text classifier mistakes the near lane tangent for a straight road.
    if len(curving)>=2 and (all(p["left"]>0 for p in curving) or all(p["left"]<0 for p in curving)):
        straight_pairs=sum(abs(p["left"])<=20 and abs(p["right"])<=20 for p in pairs)
        shape="直弯组合" if straight_pairs>=2 else "弯道"
        accept("road_shape",shape,"两侧车道边界连续同向曲率")
    elif "road_shape" not in verified and not curving and "弯道" not in votes("road_shape") and count(lambda o:o["straight"])>=3 and sum(
            abs(p["left"])<=20 and abs(p["right"])<=20 for p in pairs)>=3:
        accept("road_shape","直路","两侧车道边界连续低曲率及车道汇聚")
    if "十字路口" in proposals.get("junction",[]) and votes("junction")==["十字路口","十字路口"]:
        accept("junction","十字路口","双模型及实际相交道路几何")
    if "junction" not in verified and "无路口" in votes("junction") and all(v in ("无路口",None) for v in votes("junction")) and count(
            lambda o:o.get("boundary_left",0)>=.30 and o.get("boundary_right",0)>=.35 and o["road_pixels"]>=4500)>=5 and not count(
            lambda o:o["signal"]>=25 or o["crosswalk"]>=70):
        accept("junction","无路口","连续可见道路两侧边界及无相交道路证据")
    junction_votes=votes("junction")
    signal_proof="红绿灯" in confirmed.get("traffic_sign",[])
    strong_junction=count(lambda o:o.get("junction_arms",0)>=.72 and o["signal"]>=150)>=2 and count(
            lambda o:o["crosswalk"]>=500 or o["signal"]>=500)>=2
    continuous_junction=signal_proof and count(lambda o:o.get("junction_arms",0)>=.72)>=3 and count(lambda o:o["signal"]>=100)>=2
    if "junction" not in verified and any(v in ("十字路口","T型路口") for v in junction_votes) and (strong_junction or continuous_junction):
        # The physical intersection is observable even where the four-way and
        # T-junction evidence disagrees; keep the broad label in that case.
        accept("junction","路口","双侧相交道路、红绿灯及连续路口证据")
    return verified,proof


def semantic_box_support(detection,frames,masks,ids,sign_observations=()):
    """Use the independent segmentation model to confirm visible raw boxes."""
    import numpy as np
    verified={"objects":{},"traffic_sign":{}}
    for frame,mask in zip(frames,masks):
        h,w=mask.shape
        options=[]
        for d in object_detections(frame) if "objects" in frame else []:
            raw=d.get("raw_label","")
            names={"car":["car"],"truck":["truck"],"bus":["bus"],"person":["person"],
                   "bicycle":["bicycle","bicyclist"],"motorcycle":["motorcycle","motorcyclist"],
                   "train":["on rails"],"bird":["bird"],"dog":["ground animal"],"cat":["ground animal"],
                   "horse":["ground animal"],"sheep":["ground animal"],"cow":["ground animal"]}.get(raw,[])
            if d["score"]>=.60 and names:options.append(("objects",d["label"],d,names))
        for d in frame.get("signs",[]):
            if sign_decision(d)=="front" and d["label"] in RAW_SIGN_LABEL and d["score"]>=.55:
                options.append(("traffic_sign",RAW_SIGN_LABEL[d["label"]],d,["traffic sign (front)"]))
        for obs in (() if frame.get("tsr_v4") else sign_observations or ()):
            for b in obs.get("boxes",[]):
                if b.get("frame_index")==frame["index"]:
                    options.append(("traffic_sign","指路标志",dict(box=b["box_norm"],score=b["score"],open_vocabulary=True),["traffic sign (front)"]))
        for dim,label,det,names in options:
            x1,y1,x2,y2=[int(v*(w if j%2==0 else h)) for j,v in enumerate(det["box"])]
            x1=max(0,min(w-1,x1));x2=max(x1+1,min(w,x2));y1=max(0,min(h-1,y1));y2=max(y1+1,min(h,y2))
            area=(x2-x1)*(y2-y1)
            if area<30:continue
            region=mask[y1:y2,x1:x2]
            pixels=int(np.isin(region,[ids[n] for n in names if n in ids]).sum())
            corrected_from=None
            if dim=="objects" and label in ("小车","大车","公交车") and pixels/area<.15:
                votes={cn:int((region==ids[en]).sum()) for cn,en in
                       (("小车","car"),("大车","truck"),("公交车","bus")) if en in ids}
                if votes:
                    alt=max(votes,key=votes.get)
                    if alt!=label and votes[alt]/area>=.60:
                        corrected_from=label
                        label=alt
                        pixels=votes[alt]
            threshold=.45 if det.get("open_vocabulary") else .30
            if pixels<20 or pixels/area<threshold:continue
            track=dict(frames=[frame["index"]],boxes=[det["box"]],
                  scores=[det["score"]],max_conf=det["score"],method="YOLO与独立语义分割",
                  semantic_pixels=pixels,semantic_fraction=round(pixels/area,4),source="vision_semantic")
            if corrected_from:
                track["corrected_from"]=corrected_from
            verified[dim].setdefault(label,[]).append(track)
    accepted={}
    for dim,labels in verified.items():
        supported={}
        for label,observed_tracks in labels.items():
            distinct={t["frames"][0] for t in observed_tracks}
            strong=[t for t in observed_tracks if t["max_conf"]>=.65 and t["semantic_fraction"]>=.60 and t["semantic_pixels"]>=35]
            if len(distinct)>=2:supported[label]=observed_tracks
            elif strong:supported[label]=strong
        if supported:accepted[dim]=dict(tracks=supported,method="目标检测与语义分割")
    # A guide board can be semantically verified on representative frames and
    # tracked by the open-vocabulary detector on all the other actual frames.
    # Only extend the *same spatial track* supported by sign pixels.
    confirmed_guides=accepted.get("traffic_sign",{}).get("tracks",{}).get("指路标志",[])
    if confirmed_guides and sign_observations:
        by_frame={}
        for obs in sign_observations:
            for b in obs.get("boxes",[]):
                by_frame.setdefault(b["frame_index"],[]).append(dict(label="指路标志",box=b["box_norm"],score=b["score"]))
        def panel_candidates(frame):
            return [] if frame.get("tsr_v4") else by_frame.get(frame["index"],[])
        dense=[]
        for track in tracks(detection["frames"],panel_candidates):
            hits=[support for support in confirmed_guides if any(
                det["frame"]==support["frames"][0] and overlap(det["box"],support["boxes"][0])>=.50 for det in track)]
            if len({x["frames"][0] for x in hits})<2 and not any(
                    x["max_conf"]>=.75 and x["semantic_fraction"]>=.60 for x in hits):
                continue
            support_frames=sorted({x["frames"][0] for x in hits})
            dense.extend(dict(frames=[det["frame"]],boxes=[det["box"]],scores=[det["score"]],
                max_conf=det["score"],source="vision_semantic",method="开放词汇连续轨迹与语义标志像素关联",
                corroborated_frames=support_frames) for det in track if not any(
                    det["frame"]==x["frames"][0] and overlap(det["box"],x["boxes"][0])>=.50 for x in confirmed_guides))
        confirmed_guides.extend(dense)
    return accepted


def merge_context_geometry(context,geometry,summary):
    for dim,values in geometry.get("verified",{}).items():
        if dim in ("objects","traffic_sign"):
            prior=summary.get("proof",{}).get(dim,{})
            additions={}
            for label,tracks_found in geometry["proof"][dim]["tracks"].items():
                for track in tracks_found:
                    i=track["frames"][0]
                    box=track["boxes"][0]
                    duplicates=[(old_label,t) for old_label,ts in prior.items() for t in ts
                                if i in t["frames"] and overlap(box,t["boxes"][t["frames"].index(i)])>=.55]
                    if any(old_label==label or t.get("source")=="lidar_camera" for old_label,t in duplicates):
                        continue
                    if duplicates and not track.get("corrected_from"):
                        continue
                    additions.setdefault(label,[]).append(track)
            if additions:
                context["verified"][dim]=sorted(additions)
                context["proof"][dim]=dict(method="目标检测与独立语义分割",tracks=additions)
        elif dim=="static_obstacles":
            context["verified"][dim]=sorted(set(context["verified"].get(dim,[]))|set(values))
            context["proof"][dim]=geometry["proof"][dim]
        elif not context["verified"].get(dim) or (dim=="road_shape" and values in (["弯道"],["直弯组合"])
                and geometry["proof"][dim].get("method")=="两侧车道边界连续同向曲率") or (dim=="weather" and values==["晴天"] and context["verified"].get(dim) in (["晴天"],["阴天"])):
            context["verified"][dim]=values
            context["proof"][dim]=geometry["proof"][dim]
    return context


def semantic_static_boxes(frames,masks,ids):
    import cv2
    import numpy as np
    boxes=[]
    for frame,mask in zip(frames,masks):
        height,width=mask.shape
        for name,label in (("barrier","隔离设施"),("guard rail","护栏")):
            if name not in ids:
                continue
            binary=(mask==ids[name]).astype("uint8")
            _,regions,components,_=cv2.connectedComponentsWithStats(binary)
            for component,(x,y,w,h,area) in enumerate(components[1:],1):
                if area<max(80,width*height*.001) or w<12 or h<4 or area/(w*h)<.18:
                    continue
                contours,_=cv2.findContours((regions[y:y+h,x:x+w]==component).astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
                if not contours:
                    continue
                contour=max(contours,key=cv2.contourArea)
                outline=cv2.approxPolyDP(contour,1.5,True).reshape(-1,2)
                if len(outline)<3:
                    continue
                boxes.append(dict(label=label,frame_index=frame["index"],
                    box_norm=[float(x/width),float(y/height),float((x+w)/width),float((y+h)/height)],
                    polygon=[[round(float((x+px)/width),5),round(float((y+py)/height),5)] for px,py in outline],
                    mask_fraction=round(float(area/(w*h)),4),source="semantic_mask"))
    return boxes


def dense_static_boxes(segmenter,detection,sample,masks,ids,frame_cache=None,mask_cache=None,executor=None):
    initial=semantic_static_boxes(sample,masks,ids)
    if not initial:
        return []
    # The representative masks establish that a barrier is present. Decode
    # the remaining distinct frames in bounded chunks for pixel-accurate boxes.
    frames=distinct_frames(detection["frames"])
    indices={f["index"] for f in sample}
    result=list(initial)
    remaining=[f for f in frames if f["index"] not in indices]
    for start in range(0,len(remaining),9):
        group=remaining[start:start+9]
        images=list(executor.map(read_matching_frame,group)) if executor else [read_matching_frame(f) for f in group]
        if any(image is None for image in images):
            raise ValueError("静态障碍物源帧已变更")
        result.extend(semantic_static_boxes(group,segmenter.semantic_masks(images),ids))
    # Require repeated, independently observed pixels to confirm a class.
    labels={b["label"] for b in result if len({x["frame_index"] for x in result if x["label"]==b["label"]})>=2}
    return [b for b in result if b["label"] in labels]


def inspect_context(segmenter, detection, context, confirmed, frame_cache=None, mask_cache=None, executor=None, sign_observations=()):
    import cv2
    frames=distinct_frames(detection["frames"])
    if len(frames)<5:
        raise ValueError("独立帧不足")
    sample=[frames[round(i*(len(frames)-1)/4)] for i in range(5)]
    indices=[frame["index"] for frame in sample]
    images=context_images(detection["frames"],indices,frame_cache if frame_cache is not None else {},executor)
    if any(image is None for image in images):
        raise ValueError("源帧内容已变更")
    ids={label.lower():int(key) for key,label in segmenter.names.items()}
    masks=context_masks(segmenter,indices,images,mask_cache if mask_cache is not None else {})
    observations=[dict(frame=frame["index"],**road_observation(
        cv2.resize(image,(640,360),interpolation=cv2.INTER_AREA),mask,ids))
        for frame,image,mask in zip(sample,images,masks)]
    geometry=shadow_context(context,observations,confirmed.get("time")==["白天"])
    verified,proof=verify_context_geometry(context,geometry,confirmed)
    for dim,entry in semantic_box_support(detection,sample,masks,ids,sign_observations).items():
        verified[dim]=sorted(entry["tracks"])
        proof[dim]=entry
    static_boxes=dense_static_boxes(segmenter,detection,sample,masks,ids,frame_cache,mask_cache,executor)
    if static_boxes:
        geometry["static_boxes"]=static_boxes
        labels=sorted({b["label"] for b in static_boxes})
        verified["static_obstacles"]=labels
        proof["static_obstacles"]=dict(method="逐帧语义分割连通区域",labels=labels,boxes=static_boxes)
    geometry["semantic_presence"]={
        "traffic_sign":[dict(frame=f["index"],pixels=int(sum((mask==ids[n]).sum() for n in ("traffic sign (front)","traffic sign (back)","traffic light") if n in ids))) for f,mask in zip(sample,masks)],
        "static_obstacles":[dict(frame=f["index"],pixels=int(sum((mask==ids[n]).sum() for n in ("barrier","guard rail") if n in ids))) for f,mask in zip(sample,masks)]}
    geometry["verification_policy"]="context-geometry-proof-v4"
    geometry["verified"]=verified
    geometry["proof"]=proof
    return geometry


class ContextVerifier:
    """Independent image-text scores over representative real frames.

    The result is a review candidate, with both models' numerical evidence.
    No generative model is allowed to fill missing contextual labels.
    """
    def __init__(self):
        import torch
        from transformers import CLIPProcessor,SiglipProcessor
        self.torch=torch
        self.device="cuda" if not core.service_endpoint() and torch.cuda.is_available() else "cpu"
        self.dtype=torch.float16 if self.device=="cuda" else torch.float32
        descriptions=[]
        self.spans={}
        for dim,labels in CONTEXT_LABELS.items():
            start=len(descriptions)
            descriptions.extend("A dashcam photograph of "+text+"." for text in labels.values())
            self.spans[dim]=(start,len(descriptions))
        self.models=[]
        self.segmenter=None
        self.context_workers=ThreadPoolExecutor(max_workers=12)
        self.image_batch=16
        configs=[
            (core.CLIP,CLIPProcessor),
            (core.SIGLIP,SiglipProcessor),
        ]
        for name,processor_class in configs:
            proc=processor_class.from_pretrained(name,local_files_only=True)
            from perception_engine import encoder
            model=encoder(name,self.device,self.dtype)
            inputs=proc(text=descriptions,padding="max_length",truncation=True,return_tensors="pt")
            inputs={k:v.to(self.device) for k,v in inputs.items()}
            with torch.inference_mode():
                features=model.get_text_features(**inputs)
                features=torch.nn.functional.normalize(features.float(),dim=-1)
            self.models.append((name,model,proc,features))

    def close(self):
        self.context_workers.shutdown(wait=True)

    def _score_images(self, images):
        import numpy as np
        torch=self.torch
        scores=[]
        for name,model,proc,text in self.models:
            pieces=[]
            start=0
            while start<len(images):
                try:
                    inputs=proc(images=images[start:start+self.image_batch],return_tensors="pt")
                    pixels=inputs["pixel_values"].to(self.device,dtype=self.dtype)
                    with torch.inference_mode():
                        feats=torch.nn.functional.normalize(model.get_image_features(pixel_values=pixels).float(),dim=-1)
                        pieces.append((feats@text.T).cpu().numpy())
                    start+=self.image_batch
                except RuntimeError as exc:
                    if self.image_batch<=8 or "out of memory" not in str(exc).lower():raise
                    self.image_batch=8
                    inputs=pixels=feats=None
                    torch.cuda.empty_cache()
            scores.append((name,np.concatenate(pieces,axis=0)))
        return scores

    def _result(self,evidence,indices,scores,frame_cache,mask_cache):
        import numpy as np
        runs=[]
        for name,logits in scores:
            per_dim={}
            for dim,(start,end) in self.spans.items():
                labels=list(CONTEXT_LABELS[dim])
                entries=[]
                for i,row in zip(indices,logits[:,start:end]):
                    rank=np.argsort(row)[::-1]
                    entries.append(dict(frame=i,label=labels[rank[0]],margin=round(float(row[rank[0]]-row[rank[1]]),4),
                                        top=[dict(label=labels[j],score=round(float(row[j]),4)) for j in rank[:3]]))
                per_dim[dim]=entries
            runs.append(dict(model=name,frames=indices,scores=per_dim))
        candidate=aggregate_context(runs)
        verified,proof={},{}
        if "隧道" in candidate.get("scene",[]) or "晴天" in candidate.get("weather",[]):
            if self.segmenter is None:self.segmenter=RoadVerifier()
            verified,proof=corroborate_context(self.segmenter,evidence,candidate,frame_cache,mask_cache,self.context_workers)
        return dict(policy="clip-context-dual-embedding-v2",candidate=candidate,
                    agreed={k:v for k,v in candidate.items() if v},verified=verified,proof=proof,runs=runs)

    def run_many(self,evidences):
        """Batch identical representative-frame inference across independent Clips."""
        from PIL import Image
        specs=[]
        tasks=[]
        for evidence in evidences:
            frames=evidence["frames"]
            if not frames:raise ValueError("没有上下文证据帧")
            unique=[frame["index"] for frame in distinct_frames(frames)]
            indices=sorted(set(unique[round(i*(len(unique)-1)/7)] for i in range(8)))
            geometry_indices=[unique[round(i*(len(unique)-1)/4)] for i in range(5)] if len(unique)>=5 else []
            requested=sorted(set(indices)|set(geometry_indices))
            cache={}
            specs.append((evidence,indices,requested,cache,{}))
            tasks.extend(frames[i] for i in requested)
        decoded=list(self.context_workers.map(read_matching_frame,tasks))
        images=[]
        offset=0
        for evidence,indices,requested,cache,_ in specs:
            cache.update(zip(requested,decoded[offset:offset+len(requested)]))
            offset+=len(requested)
            images.extend(Image.fromarray(cache[i][:,:,::-1]) for i in indices)
        scores=self._score_images(images)
        results=[]
        start=0
        for evidence,indices,requested,frame_cache,mask_cache in specs:
            end=start+len(indices)
            result=self._result(evidence,indices,[(name,logits[start:end]) for name,logits in scores],frame_cache,mask_cache)
            results.append((result,frame_cache,mask_cache))
            start=end
        return results

    def run(self,evidence):
        return self.run_many([evidence])[0][0]
