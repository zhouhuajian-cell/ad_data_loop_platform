"""Shared traffic sign mining policy. Coordinates are pixels on the original RGB frame."""
import hashlib
import unicodedata
from pathlib import Path

if __package__:
    from . import tsr_country
else:
    import tsr_country

VERSION = "tsr-mining-1.0-rc3" if not tsr_country.active_pin() else tsr_country.VERSION
SHA256 = "4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd"
LABEL = "traffic sign"
CLASSES = ("speed_limit", "prohibition", "warning", "mandatory", "guide", "signal", "crosswalk")
ALIASES = ("tsr", "道路tsr", "交通标牌", "交通标志", "交通标志牌", "交通标识牌",
           "交通标识", "道路交通标识", "道路交通标牌", "道路交通标志", "道路交通标志牌",
           "道路交通标识牌", "道路标志牌", "道路标识牌", "路牌", LABEL, "traffic signs")
PROMPTS = [LABEL, "a traffic sign", "background", "road", "building"]


def is_sign(text):
    return unicodedata.normalize("NFKC", str(text)).strip().lower() in ALIASES


def contract():
    bundle=tsr_country.active_release()
    pins={k:v.pin for k,v in bundle.entries.items()} if isinstance(bundle,tsr_country.RouteTable) else {}
    return dict(policy=VERSION, sha256=SHA256, country_release=tsr_country.active_pin(),country_pins=pins,
                code=hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest())


def iou(a, b):
    x, y, u, v = a[:4]
    l, t, r, d = b[:4]
    area = max(0, min(u, r)-max(x, l))*max(0, min(v, d)-max(y, t))
    return area / max(1, (u-x)*(v-y)+(r-l)*(d-t)-area)


def candidates(rows, threshold, primary=True, scale=1):
    result = []
    for x, y, u, v, score, k in sorted(rows, key=lambda row: -row[4]):
        if score < threshold or min(u-x, v-y) < (8 if primary else 16):
            continue
        if (primary and CLASSES[int(k)] == "signal") or (not primary and k >= 2):
            continue
        box = [round(c*scale) for c in (x, y, u, v)]
        if any(iou(box, h["box"]) >= .5 for h in result):
            continue
        result.append(dict(label=LABEL, score=score, detection=score, box=box,
                           source="tsr_sign.pt" if primary else "world+dino",
                           tsr_class=CLASSES[int(k)] if primary else LABEL,
                           priority=primary, expanded=not primary))
    return result


def supplement(world, grounded, threshold):
    # Both models must see the same object. At least one must meet the user's cutoff.
    hits = []
    for h in world:
        score = max((g["score"] for g in grounded if g["label"] == LABEL
                     and iou(g["box"], h["box"]) >= .35), default=0)
        if score >= .25 and max(score, h["score"]) >= threshold:
            hits.append(dict(h, dino_score=score, score=max(score, h["score"])))
    return hits


class SignMiner:
    def __init__(self, engine, cfg=None):
        self.engine = engine
        self.cfg = cfg or {}
        path = engine.core.SIGN_MODEL
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != SHA256:
            raise RuntimeError("TSR 权重摘要不匹配，禁止降级")
        self.primary = engine.detector(path)
        if self.primary.names != dict(enumerate(CLASSES)):
            raise RuntimeError("TSR 类别顺序不匹配")
        self.release = tsr_country.active_release()
        self.specialists = {}
        self.v4_pipelines = {}
        self.fine = None
        self.world = None
        self.semantic = None
        self.prompt = None
        if self.cfg.get("condition") or self.cfg.get("exclude"):
            self.vlm = engine.verifier()
            self.prompt = ("Is there a road traffic sign in this scene?"
                           " Required condition: " + (self.cfg.get("condition") or "none") +
                           ". Reject if present: " + (self.cfg.get("exclude") or "none") +
                           ". Answer A for yes, B for no, C for unclear.")

    @staticmethod
    def predict(model, images, size, threshold):
        import numpy as np
        inputs = [np.asarray(im.convert("RGB"))[:, :, ::-1].copy() for im in images]
        out = model.predict(inputs, imgsz=size, conf=threshold, verbose=False)
        if len(out) != len(images):
            raise RuntimeError("TSR 返回帧数不一致")
        return [r.boxes.data.cpu().tolist() for r in out]

    def verify_expansion(self, image, proposals):
        """Run the established SigLIP and Qwen scene check only for dual-detector proposals."""
        if not proposals:
            return []
        if self.semantic is None:
            options = dict(target="交通标牌", labels=["交通标牌 "], mode="object",
                           confidence=.35, condition="", exclude="", expand=True)
            encoder = self.engine.ObjectEncoder(options)
            self.semantic = self.engine.ConditionMatcher(encoder, options)
        decisions, = self.semantic.match([image])
        if not decisions:
            return []
        support = max(d["score"] for d in decisions)
        return [dict(h, scene_support=support) for h in proposals]

    def match_sources(self,images,paths):
        if not self.release:
            return self.match(images)
        if len(paths)!=len(images):
            raise ValueError("TSR 帧和来源不匹配")
        return [self.match([im],tsr_country.country(path,self.cfg.get("country")))[0]
                for im,path in zip(images,paths)]

    def match(self, images, cc="", *, verification=False, audit=None):
        cut = self.cfg.get("confidence", .35)
        release=tsr_country.selected(getattr(self,"release",None),cc)
        if cc and release is None and isinstance(getattr(self,"release",None),tsr_country.RouteTable):
            cc=""  # Explicitly designated production route.
        detector=self.primary
        floor=None
        name=None
        if cc:
            if not release or cc not in tsr_country.COUNTRIES:
                raise ValueError("标牌国家模型不可用")
            route=release.data["routes"][cc]
            floor=route.get("addition_floor")
            name=route["detector"]
            model_id=(release.pin,name)
            if model_id not in self.specialists:
                path,_=release.detector(cc)
                model=self.engine.detector(path)
                if model.names!=dict(enumerate(CLASSES)):
                    raise ValueError("国家检测器类别不匹配")
                self.specialists[model_id]=model
            detector=self.specialists[model_id]
        is_v4=bool(cc and name=="v4")
        if is_v4:
            if floor is not None:
                raise ValueError("V4 cannot mix legacy fusion and primary-only verification")
            if model_id not in self.v4_pipelines:
                if __package__:
                    from .tsr_v4 import Signs
                else:
                    from tsr_v4 import Signs
                self.v4_pipelines[model_id]=Signs.from_release(release,detector)
            if audit is None:
                hits=self.v4_pipelines[model_id].match(images,cut)
            else:
                evidence=[]
                hits=self.v4_pipelines[model_id].match(images,cut,audit=evidence)
                for raw in evidence:
                    audit.append([dict(h,tsr_release=release.pin,country=cc,source_index=i)
                                  for i,h in enumerate(raw)])
        else:
            main=self.primary if floor is not None else detector
            hits = [candidates(row, cut) for row in self.predict(main, images, 960, .25)]
        missing = [i for i, row in enumerate(hits) if not row]
        if not is_v4 and missing and self.cfg.get("expand", True):
            if self.world is None:
                self.world = self.engine.detector(self.engine.core.WORLD, PROMPTS)
            views = [images[i].copy() for i in missing]
            for im in views:
                im.thumbnail((1600, 1600))
            for i, view, raw in zip(missing, views, self.predict(self.world, views, 1280, .08)):
                proposals = candidates(raw, .25, False, images[i].width/view.width)
                if proposals:
                    grounded = self.engine.ground(images[i], {LABEL: LABEL}, threshold=.25)
                    hits[i] = self.verify_expansion(images[i], supplement(proposals, grounded, cut))
        if floor is not None and floor<1:
            if __package__:
                from .tsr_fusion import merge
            else:
                from tsr_fusion import merge
            extra=self.predict(detector,images,960,.25)
            source=release.data["detectors"][name]["file"]
            hits=[merge(row,candidates(other,cut),floor,source,verification=verification)
                  for row,other in zip(hits,extra)]
        for im, row in zip(images, hits):
            if row and self.prompt and not self.vlm.verify(im, self.prompt) >= .65:
                row.clear()
            if cc and row:
                if self.fine is None or self.fine.release is not release:
                    encoder=(self.v4_pipelines[model_id].verifier.encoder.context if is_v4
                             else self.engine.ObjectEncoder({}))
                    self.fine=tsr_country.FineHeads(release,lambda ims:encoder.features(ims).float().cpu())
                self.fine.classify(cc,im,row)
                for hit in row:
                    if floor is None and not hit["expanded"]:
                        hit["source"]=release.data["detectors"][name]["file"]
                    if hit["needs_review"]:
                        hit["priority"]=False
                if is_v4:
                    row.sort(key=lambda h:(not h["priority"], h["decision"]!="front",-h["score"]))
            for hit in row:
                if self.cfg.get("labels"):
                    hit["label"] = self.cfg["labels"][0]
        return hits
