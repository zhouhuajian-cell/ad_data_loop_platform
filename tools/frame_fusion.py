"""Mining adapter for the shared perception engine."""
from collections import Counter
import os
import numpy as np
from perception_visual import PHRASES, overlap, ground, shared
from perception_features import similarities, rank


class Fusion:
    def __init__(self, labels, device="cpu"):
        self.labels = labels
        self.device = device

        self.stats = Counter()

    def schedule(self, images, ranked):
        from perception_schedule import schedule
        return schedule(self, images, ranked)

    def detect(self,image,threshold):
        return ground(image,self.labels,threshold,self.device)

    def features(self,crops):
        if os.getenv("PERCEPTION_SOCKET"):
            from perception_rpc import describe
            return describe(crops)
        return shared(self.device).describe(crops)

    def configure(self, matcher, reference=None):
        self.reference = self.features([reference])[0] if reference is not None else None
        self.matcher = matcher
        from perception_schedule import VERSION
        matcher.cfg["fusion_models"] = {
            "schedule":VERSION,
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
        # An existing localized reference match already passed the detector and
        # similarity gates. Reserve full-frame + tile inference for unresolved views.
        localized = (self.reference is not None and row and row[0].get("region") is False
                     and row[0].get("priority") and row[0]["score"]>=m.cfg["similarity"])
        candidates = [] if localized else self.detect(image,m.cfg["confidence"])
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
                eligible = [j for j,s in enumerate(scores)
                            if start+j>=len(candidates) or s>=m.cfg["similarity"]]
                if not eligible:
                    continue
                visual,local = similarities(self.reference,self.features([batch[j] for j in eligible]))
                for pos,j in enumerate(eligible):
                    sim,appearance = scores[j],visual[pos]
                    index = start+j
                    if index<len(candidates) and sim<m.cfg["similarity"]:
                        continue
                    match = (dict(label=m.cfg.get("reference_label","参考图相似区域"),
                                  score=round(float(sim),5),box=boxes[index],
                                  source=candidates[index]["source"],expanded=True)
                             if index<len(candidates) else dict(row[0]))
                    match["appearance"] = round(float(appearance),5)
                    match["patch_support"] = round(float(local[pos]),5)
                    match["patch_rank"] = round(float(rank(sim,appearance,local[pos])),5)
                    # Patch scores remain diagnostic until cross-region validation passes.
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
    engine = Fusion(labels,os.environ.get("PERCEPTION_DEVICE",m.device))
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
