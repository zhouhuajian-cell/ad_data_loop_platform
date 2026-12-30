"""Selective RC16 recognition. Preserve localization, abstain into Other."""
import hashlib
from functools import lru_cache
from pathlib import Path
import numpy as np

BANK_SHA = "cea15f56ce65eb5551a0c5c1d6b51f9d214240f168b6e692c20d8b921cafee0f"
ARMS = ("base", "whole", "extended", "control", "real")
CONSTRUCTION = "Warning_ConstructionSign"


@lru_cache(maxsize=1)
def bank():
    import io
    raw = Path(__file__).with_name("rc16_rocks.npy").read_bytes()
    if hashlib.sha256(raw).hexdigest() != BANK_SHA:
        raise ValueError("RC16 hard-negative digest mismatch")
    return np.load(io.BytesIO(raw), allow_pickle=False)


def decide(code, codes, sc, i, similarity, floor=.65, style=None):
    if code in ("Other", "Hard_recog") or code not in codes:
        return "Other", "outside"
    if not np.isfinite(similarity) or similarity >= .78:
        return "Other", "negative"
    idx = codes.index(code)
    heads = np.stack([sc[key][i] for key in ARMS])
    probe = sc["probe"][i]
    if not np.isfinite(heads).all() or not np.isfinite(probe).all():
        return "Other", "invalid"
    mean = heads.mean(0)
    lead = mean[idx] - max(mean[:idx].max(initial=0), mean[idx+1:].max(initial=0))
    votes = int((heads.argmax(1)==idx).sum())
    if code == CONSTRUCTION and (votes < 4 or mean[idx] < .70 or (probe[idx] < .03 and mean[idx] < .90)):
        return "Other", "construction"
    # Dedicated context heads carry the evidence for rare classes.
    specialist = {"E_SIGN_CITY_LIMIT":5, "E_SIGN_BICYCLE_STREET_END":8,
                  "E_SIGN_PEDESTRIAN_ZONE_END":10}.get(code)
    if specialist is not None:
        context = min(sc["weak0"][i,specialist], sc["weak1"][i,specialist])
        if (style is not None and style.argmax() == idx and style[idx] >= .45
                and heads[:,idx].max() >= .50 and context >= .10):
            return code, "visual_specialist"
        if context >= .45 and heads[:,idx].max() >= .55 and votes >= 2:
            return code, "specialist"
    if votes < 3 or mean[idx] < floor or lead < .20:
        return "Other", "uncertain"
    if probe.argmax() != idx and probe.max() >= .88 and mean[idx] < .90:
        return "Other", "disagreement"
    return code, "accepted"
