"""Derive localized simulation demands solely from AT/CZ training frames. CPU only."""
import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.util
import json
import os
from pathlib import Path

from rc11_metrics import iou, match, rank, short_side

PINS = {
    "rc12_small_20261229/sign/cache/train.json": "77c2978db31a35c12dcf6ba58b7d6190a5bc222aa11640b8ee08c552d9e2d527",
    "rc12_small_20261229/sign/code/rc12_signnet.py": "52dbc9b4eae73a17a017bad1c6827de2cbf7cbbd5bf0d05680865e71f81e6839",
    "rc12_small_20261229/sign/run/final.pt": "74460bfa62b33b0f571658751c90ae34253fc8813f7cfc713fb2a6fcdbe9a840",
    "rc18_20261230/cache/train_rc18/index.json": "7bb69fc0d2a503485188733262c6e0ae82f2710756425fced37fd7e1165ae6f1",
    "rc18_20261230/locked/train_rc18.json": "ad3c67de9b3f9adfdd026f7cbe4cba05406daf02844e3d41d460185da0b3388a",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def local_asset(root, name):
    path = root / name
    if path.resolve(strict=True) != path or path.stat().st_dev != root.stat().st_dev:
        raise ValueError("expected a regular asset on the archive device")
    return path


def scale(box):
    size = short_side(box)
    return "small" if size < 24 else "medium" if size < 48 else "near"


def illumination(luma):
    return "dark" if luma < 65 else "bright" if luma >= 155 else "normal"


def category(code):
    return "Other" if code == "Hard_recog" else code


def events(gt, ignore, detections, classes):
    """One mutually exclusive decision per GT, plus unmatched predictions."""
    if len(classes) != len(detections):
        raise ValueError("wrong prediction count")
    lookup = {tuple(b): category(c) for (b, _), c in zip(detections, classes)}
    if len(lookup) != len(classes):
        raise ValueError("duplicate detection")
    ranked, _ = rank(dict(front=[x[0] for x in gt], ignore=ignore),
                     [dict(box=b, score=float(q)) for b, q in detections])
    found = {}
    for (_, b, _), gi in zip(ranked, match(ranked, .5)):
        predicted = lookup[tuple(b)]
        if gi is None:
            yield "false_positive", predicted, scale(b), None, b
        else:
            found[gi] = predicted
    for gi, (b, label, *_) in enumerate(gt):
        truth = category(label)
        prediction = found.get(gi)
        if prediction is None:
            reason = "miss"
        elif truth == prediction:
            reason = "correct"
        elif prediction == "Other":
            reason = "abstain"
        else:
            reason = "wrong"
        yield reason, truth, scale(b), prediction, b


def demand(root):
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    import cv2
    import numpy as np
    import torch
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    root = Path(root).resolve(strict=True)
    if root == Path("/mnt") or Path("/mnt") in root.parents:
        raise ValueError("expected local disk")
    paths = {}
    for name, expected in PINS.items():
        path = local_asset(root, name)
        if digest(path.read_bytes()) != expected:
            raise ValueError("input changed: "+name)
        paths[path.name] = path
    train = defaultdict(list)
    for item in json.loads(paths["train.json"].read_bytes()):
        if item["country"] in ("AT", "CZ"):
            train[item["sha"]].append(item["box"])
    alignment = defaultdict(Counter)
    gt = {r["sha"]: r for r in json.loads(paths["train_rc18.json"].read_bytes())
          if r["country"] in ("AT", "CZ") and r["sha"] in train}
    spec = importlib.util.spec_from_file_location("rc12_signnet", paths["rc12_signnet.py"])
    sign = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sign)
    state = torch.load(paths["final.pt"], map_location="cpu", weights_only=True)
    codes = state["codes"]
    net = sign.net(len(codes), len(state["speeds"]))
    net.load_state_dict(state["weights"])
    net.eval()
    counts, frames = Counter(), Counter()
    cases, context, confusion = defaultdict(set), defaultdict(set), defaultdict(Counter)
    monitor = set()
    for row in json.loads(paths["index.json"].read_bytes()):
        sha = row["sha"]
        if sha not in gt:
            continue
        if sha in monitor:
            raise ValueError("duplicate source")
        monitor.add(sha)
        t = gt[sha]
        country = t["country"]
        if row["country"] != country or t.get("bad", {}).get("invalid") or t.get("missing"):
            raise ValueError("untrusted truth")
        source = local_asset(root, "rc18_20261230/images/" + sha + ".jpg")
        raw = source.read_bytes()
        if digest(raw) != sha:
            raise ValueError("frame changed")
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if im is None or list(im.shape[1::-1]) != t["size"]:
            raise ValueError("image mismatch")
        luma = cv2.cvtColor(cv2.resize(im, (64, 64), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        light = illumination(float(luma.mean()))
        frames[country] += 1
        for box, code, *_ in t["gt"]:
            if short_side(box) >= 24:
                best = max(iou(box, b) for b in train[sha])
                alignment[country, code].update(n=1, below50=int(best < .50), below95=int(best < .95))
        detections = row["M"]
        labels = []
        if detections:
            crops = np.stack([sign.crop(im, box) for box, _ in detections])
            with torch.inference_mode():
                out = net(sign.normalize(torch.from_numpy(crops)))[:, :len(codes)]
                labels = [codes[i] for i in out.argmax(1).tolist()]
        for reason, code, size, predicted, box in events(t["gt"], t["ignore"], detections, labels):
            if code not in codes:
                raise ValueError(code)
            key = (country, code, size, light, reason)
            counts[key] += 1
            cases[key].add(sha)
            context[key].add(digest(json.dumps([sha, box], separators=(",", ":")).encode()))
            if predicted:
                confusion[key][predicted] += 1
    if monitor != set(gt):
        raise ValueError("index incomplete")
    rows = []
    for key, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0])):
        country, code, size, light, reason = key
        if reason == "correct":
            continue
        positive = reason != "false_positive" and code != "Other"
        rows.append(dict(country=country, code=code, size=size, light=light, reason=reason,
                         count=count, frames=len(cases[key]), target=positive,
                         suggested=count if positive else 0,
                         predicted=dict(confusion[key]), trace=digest("".join(sorted(context[key])).encode())))
    geometry = [dict(country=cc, code=code, **values)
                for (cc, code), values in sorted(alignment.items())]
    return dict(inputs=PINS, frames=dict(frames), rows=rows, alignment=geometry, model="RC10M+SignNet", size_floor=24,
                split="train_rc18 intersect SignNet train", frames_digest=digest("".join(sorted(monitor)).encode()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", help="server-local tsr_sign_global/runs")
    print(json.dumps(demand(parser.parse_args().root), sort_keys=True, allow_nan=False))
