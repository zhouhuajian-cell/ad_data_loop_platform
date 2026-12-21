"""Single-reference reranking for offline, human-reviewed scene retrieval."""
from dataclasses import dataclass

import re

import numpy as np


@dataclass(frozen=True)
class Match:
    similarity: float
    region: int
    evidence: str


def views(image, boxes):
    """Context windows + detector crops in original image coordinates."""
    w, h = image.size
    windows = [(0, 0, w, h)]
    for x, y, right, bottom in (
        (0, .21, .5, .88), (.25, .21, .75, .88), (.5, .21, 1, .88),
        (0, .44, 1, .85), (.18, .55, .82, .86)
    ):
        windows.append((round(x*w), round(y*h), round(right*w), round(bottom*h)))
    for x, y, right, bottom, confidence, _ in boxes[:12]:
        if confidence < .16 or min(right-x, bottom-y) < 10:
            continue
        pad = .16 * max(right-x, bottom-y)
        windows.append((max(0, x-pad), max(0, y-pad), min(w, right+pad), min(h, bottom+pad)))
    return windows


def rerank(similarities, evidence, scene_score, verifier_margin, *, minimum=.72):
    """Require semantic corroboration. Region index is never a target annotation."""
    values = np.asarray(similarities, dtype=float)
    if values.ndim != 1 or not values.size or not np.isfinite(values).all():
        raise ValueError("invalid similarity vector")
    if not np.isfinite([scene_score, verifier_margin]).all() or not 0 <= minimum <= 1:
        raise ValueError("invalid threshold or score")
    j = int(values.argmax())
    score = float(values[j])
    if evidence is not None and (not isinstance(evidence, str) or not evidence.strip()):
        raise ValueError("expected a named evidence channel")
    if evidence and score >= minimum:
        return Match(score, j, evidence)
    # Semantic scores alone can favor hard negatives in a new domain.
    # Without grounded evidence, ask both independent checks for support.
    if score >= minimum and scene_score >= 3.0 and verifier_margin >= .6:
        return Match(score, j, "semantic_review")
    return None


def recording_key(filename):
    """Group warehouse AVI/JPG siblings across cameras within one project."""
    match = re.search(r"(?<![0-9])([0-9]{8}_[0-9]{6}_[0-9]+)(?=[_.]|$)", filename)
    if not match:
        raise ValueError("missing capture timestamp or segment")
    return match[1]


def search_frame(image, boxes, embed, reference, evidence, scene_score, verifier_margin,
                 *, minimum=.72):
    """In-memory pass over a shortlisted frame. embed returns a matrix per batch."""
    ref = np.asarray(reference, dtype=float)
    if ref.ndim != 1 or not np.isfinite(ref).all() or not np.linalg.norm(ref):
        raise ValueError("invalid reference")
    ref = ref / np.linalg.norm(ref)
    windows = views(image, boxes)
    scores = []
    for start in range(0, len(windows), 8):
        batch = [image.crop(window) for window in windows[start:start+8]]
        vectors = np.asarray(embed(batch), dtype=float)
        if vectors.shape != (len(batch), ref.size):
            raise ValueError("incompatible region embeddings")
        norms = np.linalg.norm(vectors, axis=1)
        if not np.isfinite(norms).all() or (norms == 0).any():
            raise ValueError("invalid region embeddings")
        scores.extend((vectors @ ref) / norms)
    return rerank(scores, evidence, scene_score, verifier_margin, minimum=minimum)
