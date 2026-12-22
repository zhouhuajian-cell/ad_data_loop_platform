"""Optional scene reranking. No vector, source image or score is a label."""
import struct
from pathlib import Path

import numpy as np


BACKGROUND = ("a street with cars", "flat asphalt road", "a zebra crossing painted on the road",
              "shadows on the street", "a permanent fence", "a guard rail along the road")


def contrast(vectors, bank):
    scores = vectors @ bank.T
    return scores[:, :2].mean(1) - scores[:, 2:].max(1)


def text_bank(m, label):
    import torch
    from frame_recall import CONCEPTS
    prompts = list(CONCEPTS[m.names.index(label)]) + list(BACKGROUND)
    tokens = m.proc(text=prompts, padding="max_length", return_tensors="pt")
    with torch.inference_mode():
        v = m.model.get_text_features(**{k: x.to(m.device) for k, x in tokens.items()})
        return torch.nn.functional.normalize(v.float(), dim=-1).cpu().numpy()


class SceneRank:
    def __init__(self, file, bank):
        self.file, self.bank = Path(file), bank
        self.version = self.identity(self.file.stat())
        with self.file.open("rb") as stream:
            header = stream.read(45)
        if len(header) != 45:
            raise ValueError("short index")
        magic, self.dim, self.count = struct.unpack_from("<4siq", header)
        if (magic != b"IxFI" or self.dim != bank.shape[1] or self.count <= 0
                or struct.unpack_from("<Q", header, 37)[0] != self.dim*self.count
                or self.version[-1] != 45 + 4*self.dim*self.count):
            raise ValueError("incompatible index")

    @staticmethod
    def identity(st):
        return st.st_dev, st.st_ino, st.st_mtime_ns, st.st_size

    def apply(self, metadata, matches):
        import os
        todo = []
        for meta, row in zip(metadata, matches):
            idx = getattr(meta.get("path"), "vector_id", None)
            if row and "rank_score" in row[0] and type(idx) is int and 0 <= idx < self.count:
                todo.append((idx, row[0]))
        if not todo:
            return 0
        features = []
        with self.file.open("rb") as stream:
            if self.identity(os.fstat(stream.fileno())) != self.version:
                raise ValueError("index changed")
            for idx, _ in todo:
                stream.seek(45 + 4*self.dim*idx)
                features.append(np.frombuffer(stream.read(4*self.dim), "<f4", self.dim))
            if self.identity(os.fstat(stream.fileno())) != self.version:
                raise ValueError("index changed")
        delta = contrast(np.stack(features), self.bank)
        for (_, hit), score in zip(todo, delta):
            if np.isfinite(score):
                hit["scene_margin"] = round(float(score), 5)
                hit["rank_score"] = round(hit["rank_score"] + float(score), 5)
        return int(np.isfinite(delta).sum())


def rerank(m, metadata, matches, status):
    cfg = m.cfg
    # Fusion's public reference_label is deliberately generic.
    label = cfg.get("reference_route") or (m.names[m.cls] if m.cls is not None else None)
    if label not in m.names or not any(matches) or "scene_fallback" in status:
        return
    try:
        if not hasattr(m, "scene_rank"):
            root = Path("/opt/ad_mining/index_store").resolve()
            file = (root / cfg["project"] / "index.faiss").resolve()
            if file.parent.parent != root:
                raise ValueError("invalid project")
            m.scene_rank = SceneRank(file, text_bank(m, label))
        n = m.scene_rank.apply(metadata, matches)
        status["scene_ranked"] = status.get("scene_ranked", 0) + n
    except (ValueError, OSError) as exc:
        status["scene_fallback"] = type(exc).__name__


def grasp_scores(features, bank):
    if len(bank) == 4:
        return contrast(features, bank)
    scores = features @ bank.T
    # Weather and shade are alternatives, not required attributes. Check both
    # fixed installations and a subject with no matching item.
    positive = scores[:, :4].max(1)
    fixed = scores[:, 4:7].max(1)
    unrelated = scores[:, 7:].max(1)
    return np.minimum(positive-fixed, positive-unrelated)


def check_grasp(matcher, image, hits):
    """Contrast a hand-held item with a fixed fixture in the same local scene."""
    import torch
    m = matcher.parent
    if not hasattr(matcher, "grasp_bank"):
        subject, item = matcher.pair_prompts
        noun = ("an " if item[0].lower() in "aeiou" else "a ") + item
        prompts = [f"a {subject} holding {noun}",
                   f"a {subject} carrying {noun}",
                   f"a {subject} standing next to a fixed {item}",
                   f"{noun} mounted on a cart or stand"]
        if item == "umbrella" and subject == "person":
            prompts = [prompts[0], "a person holding a portable umbrella overhead",
                       "a person walking carrying a sun umbrella", "a pedestrian holding a parasol",
                       "a person sheltering under a fixed umbrella at a street vendor stall",
                       prompts[3], "a street market stall with a large fixed parasol",
                       "a blue sky with trees overhead", "a person walking with nothing in their hands"]
        tokens = m.proc(text=prompts, padding="max_length", return_tensors="pt")
        with torch.inference_mode():
            v = m.model.get_text_features(**{k: x.to(m.device) for k,x in tokens.items()})
            matcher.grasp_bank = torch.nn.functional.normalize(v.float(), dim=-1).cpu().numpy()
    # Overlapping detector prompts may refer to exactly the same physical pair.
    pairs = {}
    for h in hits:
        a,b = h["subject_box"],h["related_box"]
        key = (*a,*b)
        if key not in pairs or h["score"] > pairs[key]["score"]:
            pairs[key] = h
    patches = []
    for x,y,r,d,l,t,u,v in pairs:
        x,y,r,d = min(x,l),min(y,t),max(r,u),max(d,v)
        pad = .25*max(r-x,d-y)
        patches.append(image.crop((max(0,x-pad),max(0,y-pad),
                                   min(image.width,r+pad),min(image.height,d+pad))))
    if not patches:
        return []
    features = np.vstack([m.features(patches[i:i+6]).cpu().numpy()
                          for i in range(0,len(patches),6)])
    margins = grasp_scores(features, matcher.grasp_bank)
    return [dict(hit, grasp_margin=round(float(score),5))
            for hit,score in zip(pairs.values(),margins) if score > 0]
