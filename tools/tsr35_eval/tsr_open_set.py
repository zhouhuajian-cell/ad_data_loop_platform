"""Post-classification rejection. No geometric changes or reference-image lookups."""
from functools import lru_cache
import hashlib, io
from pathlib import Path
import numpy as np

DIGEST="fcc8314bf5fc5767ebe4b24bff7ca0614662d1656db3f4f74b4efb6afd635164"
@lru_cache(maxsize=1)
def data():
    raw=Path(__file__).with_name('semantic-guard.npz').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=DIGEST:
        raise RuntimeError("Unexpected open-set model version")
    with np.load(io.BytesIO(raw),allow_pickle=False) as f:
        return f["features"],f["weights"]

def score_tags(X):
    refs,weights=data()
    values=np.exp(4*(X@refs.T-1))@weights
    tags=['height','weight','rocks','outside','unclear','']
    limits=(.61,.73,.85,.86,.90,np.inf)
    return [tags[j] if row[j]>=limits[j] else '' for row,j in zip(values,values.argmax(1))]
