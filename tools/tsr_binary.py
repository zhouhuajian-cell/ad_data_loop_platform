"""Class-agnostic sign-face decision. No fine-label or typography input."""
import hashlib
import io
from pathlib import Path
import numpy as np

VERSION="tsr-front-binary-1.0-rc1"


def features(x):
    x=np.asarray(x,dtype=np.float32)
    if x.ndim!=2 or x.shape[1]!=768 or not np.isfinite(x).all():
        raise ValueError("invalid DINO sign evidence")
    tokens=x.reshape(len(x),2,384)
    scales=np.linalg.norm(tokens,axis=2,keepdims=True)
    if np.any(scales<=0):
        raise ValueError("empty descriptor")
    return (tokens/scales).reshape(len(x),768)/np.sqrt(2.)


def predict(vectors,params):
    from scipy.special import expit
    x=features(vectors)
    if str(params["version"])!=VERSION or params["weights"].shape!=(769,):
        raise ValueError("incompatible sign face model")
    w=params["weights"]
    return expit(x@w[:-1]+w[-1])


def load(path,pin):
    raw=Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("sign face model changed")
    with np.load(io.BytesIO(raw),allow_pickle=False) as data:
        params=dict(data)
    if (str(params["version"])!=VERSION or not np.isfinite(params["weights"]).all()
            or not 0<=float(params["low"])<=float(params["cut"])<=float(params["high"])<=1):
        raise ValueError("invalid binary decision thresholds")
    return params


def combine_face(previous,probability,limits):
    """A binary, pre-taxonomy decision. A confirmed back or rejection cannot be upgraded."""
    if previous not in {"front","review","reject","back"} or not 0<=probability<=1:
        raise ValueError("invalid face evidence")
    if previous=="front":
        return "front" if probability>=limits["veto"] else "review"
    if previous=="review" and probability>=limits["rescue"]:
        return "front"
    return previous


def split(hits,vectors,params):
    """Production scores stay separate. No automatic publication, weak hits require strong face support."""
    if len(hits)!=len(vectors):
        raise ValueError("candidate count mismatch")
    accepted=[]
    review=[]
    if not hits:
        return accepted,review
    prob=predict(vectors,params)
    for hit,z in zip(hits,prob):
        detector=float(hit["score"])
        if not 0<=detector<=1 or not np.isfinite(z):
            raise ValueError("nonfinite score")
        if hit.get("simulation_only") or hit.get("decision") in ("back","reject"):
            reason="blocked"
            ok=False
        elif detector>=.35:
            ok=z>=float(params["low"])
            reason="primary" if ok else "conflict"
        else:
            ok=detector>=.10 and z>=float(params["high"])
            reason="rescued" if ok else "uncertain"
        row=dict(hit,face_score=float(z),face_policy=VERSION,face_reason=reason,
                 face_decision="front" if ok else "review",validation_only=True,
                 needs_review=True,training_eligible=False)
        (accepted if ok else review).append(row)
    return accepted,review
