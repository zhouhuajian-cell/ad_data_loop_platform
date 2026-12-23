"""Optional frame-level veto on specialist proposals, never a proposal source."""
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path

import numpy as np

VERSION = "bump-head-1.0-rc1"
FEATURES = "siglip-so400m-384-contexts-1-1.75"


def features(matcher, items):
    from bump_context import contexts
    from perception_schedule import encode
    out = []
    for i in range(0, len(items), 6):
        batch = items[i:i+6]
        crops = [crop for im,box in batch for crop in contexts(im,box)]
        vectors = encode(matcher,crops).detach().cpu().numpy()
        out.append(vectors.reshape(len(batch), -1))
    return np.concatenate(out)


def predict(head, x):
    x = np.asarray(x,dtype=np.float64)
    w = np.asarray(head["weights"],dtype=np.float64)
    if x.ndim != 2 or w.shape != (x.shape[1],):
        raise ValueError("bump classifier feature size mismatch")
    scores = x @ w + float(head["bias"])
    if not np.isfinite(scores).all():
        raise ValueError("invalid bump classifier scores")
    return scores


@lru_cache(maxsize=1)
def load(path, digest):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("bump classifier digest mismatch")
    head = json.loads(raw)
    if head["version"] != VERSION or head["features"] != FEATURES:
        raise ValueError("incompatible bump classifier")
    if not np.isfinite(head["threshold"]):
        raise ValueError("invalid classifier threshold")
    return head


def configured():
    import perception_pipeline as core
    entry = core.manifest()["specialists"].get("bump_head")
    if not entry and not os.getenv("UE5_BUMP_HEAD"):
        return None
    path = core.checked_path("bump_head")
    return load(path, entry["sha256"])


def filter_hits(matcher, images, rows):
    if len(images) != len(rows):
        raise ValueError("unaligned classifier input")
    head = configured()
    if head is None:
        return
    from frame_road_objects import BUMP
    # The training set has no confirmed broad road-context humps. Preserve
    # signed humps, ramps and the worn-strip fallback on their own policies.
    def applicable(hit):
        return hit["label"] == BUMP and hit.get("scale") == "local-rubber"
    targets = [(im,h) for im,row in zip(images,rows) for h in row if applicable(h)]
    if not targets:
        return
    x = features(matcher,[(im,h["box"]) for im,h in targets])
    scores = predict(head,x)
    if len(scores) != len(targets):
        raise ValueError("incomplete classifier output")
    for (_,hit),score in zip(targets,scores):
        hit.update(bump_head=VERSION, bump_margin=float(score-head["threshold"]))
    for row in rows:
        row[:] = [h for h in row if not applicable(h) or h["bump_margin"] >= 0]
