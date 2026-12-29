"""Weak two-class readability probe. No main-model scores, labels or updates."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

WORK = Path("/data/models/tsr_sign_global/runs/rc12_small_20261229/sign-data")
CACHE = WORK.parent / "sign/cache"
SIDE_SHA = {
    "train": "3706ae5bd0a5785415913462ad2461be445c714f4f34c214fcc8c5fd038bd502",
    "val": "9033c8d79f8f8b7398620c38f0b31f2b0b02e85e80c23c95127e668efbf037ad",
}
LABELS = ("clear", "unreadable_proxy")
FEATURES = ("log_short_side", "absolute_log_aspect", "gray_mean", "gray_std",
            "center_std", "gradient", "laplacian", "center_gradient")
THRESHOLD = 0.5
L2 = 0.01


def features(pixels, boxes):
    # Remove most of the 12% context. BGR channel order matches the crop cache.
    part = pixels[:, 7:57, 7:57, :].astype(np.float32)
    gray = (part[..., 0] * .114 + part[..., 1] * .587 + part[..., 2] * .299) / 255
    center = gray[:, 1:-1, 1:-1]
    up, down = gray[:, :-2, 1:-1], gray[:, 2:, 1:-1]
    left, right = gray[:, 1:-1, :-2], gray[:, 1:-1, 2:]
    gradient = np.hypot(right - left, up - down)
    laplacian = left + right + up + down - 4 * center
    w, h = (boxes[:, 2:] - boxes[:, :2]).T
    if np.any((w <= 0) | (h <= 0)):
        raise ValueError("Invalid source box")
    return np.column_stack((np.log(np.minimum(w, h)), np.abs(np.log(w / h)),
                            gray.mean((1, 2)), gray.std((1, 2)),
                            center[:, 10:38, 10:38].std((1, 2)), gradient.mean((1, 2)),
                            laplacian.std((1, 2)), gradient[:, 10:38, 10:38].mean((1, 2))))


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -40, 40)))


def fit(x, y):
    if set(y) != {0, 1} or not np.isfinite(x).all():
        raise ValueError("Need two valid classes")
    mean = x.mean(0)
    scale = np.maximum(x.std(0), 1e-8)
    design = np.column_stack((np.ones(len(x)), (x - mean) / scale))
    weights = .5 / np.bincount(y)[y]
    beta = np.zeros(design.shape[1])
    penalty = np.diag([0.] + [L2] * x.shape[1])
    for _ in range(30):
        p = sigmoid(design @ beta)
        gradient = design.T @ (weights * (p - y)) + penalty @ beta
        hessian = design.T @ ((weights * p * (1 - p))[:, None] * design) + penalty
        step = np.linalg.solve(hessian, gradient)
        beta -= step
        if np.max(np.abs(step)) < 1e-9:
            break
    else:
        raise RuntimeError("Did not converge")
    return dict(mean=mean.tolist(), scale=scale.tolist(), coef=beta[1:].tolist(),
                intercept=float(beta[0]), l2=L2, threshold=THRESHOLD, target=LABELS[1],
                features=list(FEATURES), class_weight="balanced")


def predict(model, x):
    z = ((x - model["mean"]) / model["scale"]) @ model["coef"] + model["intercept"]
    return (sigmoid(z) >= model["threshold"]).astype(int)


def metrics(y, prediction):
    cm = np.zeros((2, 2), dtype=int)
    np.add.at(cm, (y, prediction), 1)
    per_class = {}
    for i, name in enumerate(LABELS):
        count, predicted, correct = int(cm[i].sum()), int(cm[:, i].sum()), int(cm[i, i])
        per_class[name] = dict(support=count, predicted=predicted, correct=correct,
                               precision=correct / predicted if predicted else None,
                               recall=correct / count if count else None)
    return dict(confusion=cm.tolist(), class_order=list(LABELS), per_class=per_class)


def read_local(path):
    if path.resolve(strict=True) != path or path.stat().st_dev != WORK.stat().st_dev:
        raise ValueError("Local files required")
    return path.read_bytes()


def dataset(split):
    side = read_local(WORK / (split + "_readability.jsonl"))
    if hashlib.sha256(side).hexdigest() != SIDE_SHA[split]:
        raise ValueError("Sidecar changed")
    mapping = {}
    for row in map(json.loads, side.splitlines()):
        key = row["sha"], tuple(row["box"])
        if key in mapping or row["code"] != "max_speed":
            raise ValueError("Invalid join key")
        mapping[key] = row["readability"]
    manifest = read_local(CACHE / (split + ".json"))
    records = json.loads(manifest)
    path = CACHE / (split + ".npy")
    if path.resolve(strict=True) != path or path.stat().st_dev != WORK.stat().st_dev:
        raise ValueError("Unexpected filesystem")
    pixels = np.load(path, mmap_mode="r", allow_pickle=False)
    if pixels.dtype != np.uint8 or pixels.shape != (len(records), 64, 64, 3):
        raise ValueError("Cache format mismatch")
    indices, boxes, labels, ids, groups = [], [], [], set(), set()
    unknown = 0
    for i, record in enumerate(records):
        if record["code"] != "max_speed":
            continue
        label = mapping.pop((record["sha"], tuple(record["box"])))
        ids.add(record["sha"])
        groups.add(record["group"])
        if label == "unknown":
            unknown += 1
            continue
        indices.append(i)
        boxes.append(record["box"])
        labels.append(LABELS.index(label))
    if mapping:
        raise ValueError("Partial coverage")
    extracted = []
    digest = hashlib.sha256()
    for i in range(0, len(indices), 256):
        crops = pixels[indices[i:i + 256]]
        digest.update(crops.tobytes())
        extracted.append(features(crops, np.array(boxes[i:i + 256], dtype=float)))
    info = dict(n=len(labels), excluded_unknown=unknown, sidecar_sha256=SIDE_SHA[split],
                manifest_sha256=hashlib.sha256(manifest).hexdigest(),
                used_pixels_sha256=digest.hexdigest())
    return np.vstack(extracted), np.asarray(labels), ids, groups, info


def run():
    x, y, train_ids, train_groups, train = dataset("train")
    model = fit(x, y)
    train["support"] = dict(zip(LABELS, np.bincount(y).tolist()))
    z, truth, val_ids, val_groups, val = dataset("val")
    if train_ids & val_ids or train_groups & val_groups:
        raise ValueError("Cross-split overlap")
    val.update(metrics(truth, predict(model, z)))
    return dict(scope="max_speed XML readability proxies only", verified_truth=False,
                main_model=False, model=model, train=train, val=val)


if __name__ == "__main__":
    if Path.cwd() != WORK or WORK.resolve() != WORK or not os.statvfs(CACHE).f_flag & os.ST_RDONLY:
        raise ValueError("Expected isolated workspace")
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:2])
    report = run()
    with Path("readability.json").open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)
    print(report["val"])
