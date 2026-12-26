"""Pinned V3 primary-only candidate. Never enable a candidate through user-supplied config."""
from pathlib import Path

if __package__:
    from . import tsr_country, tsr_mining
else:
    import tsr_country, tsr_mining

VERSION = "tsr-global-3.0-rc1"


class OfflineSigns:
    def __init__(self, engine, weight, expected):
        if engine.core.service_endpoint() or tsr_country.digest(Path(weight)) != expected:
            raise ValueError("offline candidate or digest mismatch")
        self.sha = expected
        self.name = Path(weight).name
        self.model = engine.detector(weight)
        if self.model.names != dict(enumerate(tsr_mining.CLASSES)):
            raise ValueError("TSR taxonomy mismatch")

    def match(self, images):
        rows = []
        for image in images:
            pred, = tsr_mining.SignMiner.predict(self.model, [image], 960, .25)
            if self.model.predictor.device.type != "cuda":
                raise RuntimeError("expected GPU")
            hits = tsr_mining.candidates(pred, .35)
            for hit in hits:
                hit.update(source=self.name, model_sha256=self.sha, validation_only=True)
            rows.append(hits)
        return rows


def blockers(before, candidate, negatives_verified=False):
    issues = []
    for level in ("iou50", "frame"):
        for metric in ("p", "r"):
            old = before.get(level, {}).get(metric)
            new = candidate.get(level, {}).get(metric)
            if not all(isinstance(x, (int,float)) and 0 <= x <= 1 for x in (old,new)) or new < old:
                issues.append(level+"_"+metric)
    if not negatives_verified:
        issues.append("independent_no_sign_truth")
    return issues
