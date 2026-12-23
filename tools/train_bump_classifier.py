"""Fit a class-balanced linear ridge classifier on frozen SigLIP embeddings."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import bump_classifier as bc


def reviewed_manifest(root):
    """Read box proposals only after joining their digests to reviewed decisions."""
    import sqlite3
    import check_bump_reviews as gate
    from contextlib import closing

    legacy = "225ac4793b5c4e4381e0612a22320568"
    truth = {k:y for _,k,y,_ in gate.development_cases(root/gate.DEVELOPMENT)}
    for size,job in gate.HISTORICAL.items():
        folder = root/job
        keys = {r["sha256"] for r in gate.read(folder/"rows.json")}
        yes = set(gate.read(folder/"approved.json"))
        no = set(gate.read(folder/"excluded.json"))
        if size == 210:
            record = gate.read(Path(__file__).resolve().parents[1]/"docs/bump_review_210.json")
            yes,no = gate.complete_review(job,keys,yes,no,record)
        if len(keys) != size or yes & no or yes | no != keys:
            raise ValueError("incomplete review")
        for key in keys:
            if truth.setdefault(key,int(key in yes)) != int(key in yes):
                raise ValueError("conflicting training decisions")
    rows = {}
    uri = (root/"frame-tags.sqlite3").resolve().as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        query = """SELECT path,sha,hit FROM tag_evidence e JOIN frames f ON e.frame=f.id
                   WHERE label=? AND job IN (?,?,?,?) ORDER BY job,sha,e.id"""
        for path,key,hit in db.execute(query,("减速带",legacy,gate.DEVELOPMENT,*gate.HISTORICAL.values())):
            if key not in truth:
                continue
            video,sep,_ = path.partition("/.ad-ref")
            if not sep:
                raise ValueError("missing source video")
            rows[key] = dict(key=key,path=path,box=json.loads(hit)["box"],truth=truth[key],
                             group=hashlib.sha256(video.encode()).hexdigest())
    if rows.keys() != truth.keys():
        raise ValueError("missing reviewed proposals")
    return list(rows.values())


def fit(x, y, penalty=.02):
    x = np.asarray(x,dtype=np.float64)
    y = np.asarray(y)
    if (x.ndim != 2 or len(x) != len(y) or not np.isfinite(x).all()
            or set(y.tolist()) != {0,1} or penalty <= 0):
        raise ValueError("invalid training data")
    mass = np.where(y == 1, .5 / y.sum(), .5 / (len(y)-y.sum()))
    center = mass @ x
    scale = np.sqrt(mass * len(y))
    design = (x - center) * scale[:,None]
    coefficients = np.linalg.solve(design @ design.T + penalty*np.eye(len(x)), (2*y-1)*scale)
    w = design.T @ coefficients
    return dict(version=bc.VERSION, features=bc.FEATURES, weights=w.tolist(),
                bias=float(-center @ w), threshold=0., penalty=penalty)


def metrics(y, scores):
    hit = scores >= 0
    tp = int(y[hit].sum())
    return dict(tp=tp, fp=int(hit.sum())-tp, fn=int(y.sum())-tp,
                tn=int((~hit & (y == 0)).sum()),
                precision=tp/int(hit.sum()) if hit.any() else None,
                recall=tp/int(y.sum()) if y.any() else None)


def train(rows, keys, x):
    if not rows or [r["key"] for r in rows] != list(keys) or len(set(keys)) != len(rows):
        raise ValueError("duplicate or unaligned features")
    if any(not r.get("group") or r.get("truth") not in (0,1) for r in rows):
        raise ValueError("missing video or label")
    groups = [r["group"] for r in rows]
    folds = np.array([int(hashlib.sha256(g.encode()).hexdigest(),16)%5 for g in groups])
    if set(folds) != set(range(5)):
        raise ValueError("need five populated video folds")
    y = np.array([r["truth"] for r in rows],dtype=int)
    held = np.empty(len(rows))
    for i in range(5):
        mask = folds != i
        held[~mask] = bc.predict(fit(x[mask],y[mask]),x[~mask])
    head = fit(x,y)
    membership = [[r[k] for k in ("key","group","box","truth")] for r in rows]
    head.update(training_sha256=hashlib.sha256(json.dumps(membership).encode()).hexdigest(),
                samples=len(rows), groups=len(set(groups)), positives=int(y.sum()))
    report = dict(grouped_cv=metrics(y,held), training=metrics(y,bc.predict(head,x)))
    return head,report


def extract(rows):
    import bump_stream
    from perception_bump import _encoder
    vectors = []
    for start in range(0,len(rows),6):
        batch = []
        for r in rows[start:start+6]:
            im = bump_stream.raw_rgb(r["path"])
            if bump_stream.delivery_digest(im) != r["key"]:
                raise ValueError("training frame changed")
            batch.append((im,r["box"]))
        vectors.append(bc.features(_encoder(),batch))
    return np.concatenate(vectors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--cache",type=Path)
    args = parser.parse_args()
    rows = (reviewed_manifest(args.manifest) if args.manifest.is_dir()
            else json.loads(args.manifest.read_bytes()))
    if args.cache:
        with np.load(args.cache,allow_pickle=False) as cache:
            head,report = train(rows,cache["keys"],cache["x"])
    else:
        head,report = train(rows,[r["key"] for r in rows],extract(rows))
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(head,f,allow_nan=False,sort_keys=True)
    print(json.dumps(report))
