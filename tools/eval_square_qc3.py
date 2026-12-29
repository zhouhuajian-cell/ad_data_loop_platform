"""Paired, offline QC detector evaluation. Only aggregates cross SSH."""

import argparse
from collections import Counter, defaultdict
from contextlib import redirect_stdout
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path("/data/models/tsr_sign_global/runs")
RUN = ROOT / "qc-square-20261229"
RC = ROOT / "tsr-recovery-rc8-20261227"
V3 = ROOT / "v3-ro-20261226"
BASE = Path("/opt/ad_mining/tsr_sign.pt")
BASE_SHA = "4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd"
NAMES = "speed_limit prohibition warning mandatory guide signal crosswalk".split()
COUNTRIES = ["RO", "AT", "CZ", "DE", "SK", "RU"]
MODES = ["crop", "full", "crop_then_full", "wide", "crop_then_full_then_wide"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(s):
    if not re.fullmatch("[a-f0-9]{64}", s):
        raise ValueError("invalid SHA256")
    return s


def sources(lines):
    result = {sha(line.strip()) for line in lines if line.strip()}
    if not result:
        raise ValueError("missing training hashes")
    return result


def eligible(box):
    x, y, r, b = box
    return min(r - x, b - y) >= 24


def square(box):
    x, y, r, b = box
    return 0.8 <= (r - x) / (b - y) <= 1.25


def iou(a, b):
    def area(z):
        return (z[2] - z[0]) * (z[3] - z[1])

    inter = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )
    return inter / (area(a) + area(b) - inter)


def match(box, hits):
    candidates = [(iou(box, z), score, cid) for z, score, cid in hits if score >= 0.35]
    best = max(candidates, default=(0, 0, None))
    return best[2] if best[0] >= 0.5 else None


def choices(crop, full, wide):
    original = crop if crop is not None else full
    return dict(
        zip(
            MODES,
            [crop, full, original, wide, original if original is not None else wide],
        )
    )


def predict(net, image, box=None, pad_ratio=None):
    import cv2

    left = top = 0
    sx = sy = 1
    if box is not None:
        x, y, r, b = box
        pad = int(max(r - x, b - y) * pad_ratio)
        left, top = max(0, math.floor(x) - pad), max(0, math.floor(y) - pad)
        image = image[top : math.ceil(b) + pad, left : math.ceil(r) + pad]
        h, w = image.shape[:2]
        scale = max(1.0, 320 / max(w, h))
        rw, rh = round(w * scale), round(h * scale)
        image = cv2.resize(image, (rw, rh), interpolation=cv2.INTER_CUBIC)
        sx, sy = rw / w, rh / h
    res = net.predict(
        image,
        device=0,
        imgsz=960 if box is not None else 1280,
        conf=0.35,
        verbose=False,
        save=False,
    )[0]
    hits = []
    for x, y, r, b, conf, cid in res.boxes.data.cpu().tolist():
        if not (
            x < r
            and y < b
            and all(map(math.isfinite, [x, y, r, b]))
            and 0 <= conf <= 1
            and cid in range(7)
        ):
            raise ValueError("invalid prediction")
        if conf >= 0.35:
            hits.append(
                (
                    [x / sx + left, y / sy + top, r / sx + left, b / sy + top],
                    conf,
                    int(cid),
                )
            )
    return hits


def decode(data):
    import numpy as np
    import cv2

    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("decode failed")
    return image


def val_targets(path, data):
    h, w = decode(data).shape[:2]
    targets = []
    for line in path.read_text().splitlines():
        cid, x, y, bw, bh = map(float, line.split())
        if cid not in range(7) or not (
            0 <= x <= 1 and 0 <= y <= 1 and 0 < bw <= 1 and 0 < bh <= 1
        ):
            raise ValueError("bad val label")
        box = [
            max(0, (x - bw / 2) * w),
            max(0, (y - bh / 2) * h),
            min(w, (x + bw / 2) * w),
            min(h, (y + bh / 2) * h),
        ]
        if eligible(box) and square(box):
            targets.append(("semantic", box, int(cid)))
    return targets


def panels(training, seen, audit):
    for split, count in [("native", 120), ("external", 38)]:
        rows = list(
            map(
                json.loads, (RC / "panels1" / f"{split}.jsonl").read_text().splitlines()
            )
        )
        if sum(row["country"] == "RO" for row in rows) != count:
            raise ValueError("RO panel size changed")
        for row in sorted(rows, key=lambda x: (x["country"] != "RO", x["sha"])):
            country = row["country"]
            if country not in COUNTRIES:
                continue
            group = split + "/" + country
            audit[group]["input"] += 1
            key = sha(row["sha"])
            ids = {key, sha(row.get("source_sha", key)), sha(row.get("pixel_sha", key))}
            if ids & training:
                audit[group]["fit_overlap"] += 1
                continue
            if ids & seen:
                audit[group]["duplicate"] += 1
                continue
            path = Path(row["path"])
            allowed = (
                [V3 / "holdout-all"]
                if split == "external"
                else [RC / d / "test" / country for d in ["roads01", "roads02"]]
            )
            if path.parent not in allowed or path.suffix != ".jpg":
                raise ValueError("unexpected panel path")
            labels = row["labels"]
            if set(labels) != {"ad", "rear", "ignore", "front"}:
                raise ValueError("panel schema")
            targets = [
                (kind, b, None)
                for kind in ["front", "ad", "rear"]
                for b in labels[kind]
            ]
            seen.update(ids)
            audit[group]["selected"] += 1
            yield group, path, key, targets, not any(labels.values())


def validation(training, seen, audit):
    if json.loads((V3 / "dataset.yaml").read_text())["names"] != NAMES:
        raise ValueError("val mapping")
    root = V3 / "dataset"
    counts = Counter()
    for label in sorted((root / "labels/val").glob("*.txt")):
        key = sha(label.stem)
        if key in training or key in seen:
            audit["val"]["excluded_stem"] += 1
            continue
        if not any(
            counts[int(line.split()[0])] < 64 for line in label.read_text().splitlines()
        ):
            continue
        path = root / "images/val" / (key + ".jpg")
        data = path.read_bytes()
        actual = digest(data)
        if actual in training or actual in seen:
            audit["val"]["excluded_bytes"] += 1
            continue
        targets = []
        for kind, box, cid in val_targets(label, data):
            if counts[cid] < 64:
                targets.append((kind, box, cid))
                counts[cid] += 1
        if targets:
            seen.update([key, actual])
            audit["val"]["selected"] += 1
            yield "val", path, actual, targets, False


def evaluate(net, jobs):
    stats = defaultdict(Counter)
    for group, path, key, targets, empty in jobs:
        data = path.read_bytes()
        if digest(data) != key:
            raise ValueError("image SHA mismatch")
        image = decode(data)
        full = predict(net, image)
        frame = stats[group]
        frame["frames"] += 1
        if empty:
            frame["empty_labels"] += 1
            frame["empty_with_predictions"] += bool(full)
            frame["empty_predictions"] += len(full)
        for kind, box, cid in targets:
            x, y, r, b = box
            if not (0 <= x < r and 0 <= y < b and all(map(math.isfinite, box))):
                raise ValueError("invalid target")
            whole = match(box, full)
            if not eligible(box):
                frame[kind + "_small"] += 1
                frame[kind + "_small_full"] += whole is not None
                continue
            crop = match(box, predict(net, image, box, 0.35))
            wide = match(box, predict(net, image, box, 1.5))
            groups = [group + "/" + (kind if cid is None else NAMES[cid])]
            if cid is None and square(box):
                groups.append(groups[0] + "/square")
            for name in groups:
                c = stats[name]
                c["boxes"] += 1
                for mode, hit in choices(crop, whole, wide).items():
                    c[mode] += hit is not None
                    if cid is not None:
                        c[mode + "_correct"] += hit == cid
    for name, c in stats.items():
        if name.startswith("val/"):
            for mode in MODES:
                c[mode + "_accuracy"] = c[mode + "_correct"] / c["boxes"]
                c[mode + "_conditional"] = (
                    c[mode + "_correct"] / c[mode] if c[mode] else None
                )
    return stats


def exclusions(directory):
    training = sources((directory / "train-sha.txt").read_text().splitlines())
    records = json.loads((directory / "sources.json").read_text())
    if training != {k for k, v in records.items() if v["split"] == "train"}:
        raise ValueError("training manifests disagree")
    return training, {sha(key) for key in records}


def score_curve(net, jobs):
    """Sweep post-NMS location evidence. Keep full and crop distinct from wide."""
    rows = []
    for group, path, key, targets, empty in jobs:
        data = path.read_bytes()
        if digest(data) != key:
            raise ValueError("source changed")
        image = decode(data)
        full = predict(net, image)
        if empty:
            rows.append([group,"empty",False,max((h[1] for h in full),default=0.)])
        for kind, box, cid in targets:
            if not eligible(box) or cid is not None:
                continue
            crop = predict(net,image,box,.35)
            score = max((c for rect,c,_ in crop+full if iou(rect,box)>=.5),default=0.)
            rows.append([group,kind,square(box),score])
    return rows


def paired_curve(old, new):
    events = []
    for a,b in zip(old,new):
        if a[:3] != b[:3]:
            raise ValueError("cohort changed")
        group,kind,near = a[:3]
        labels = [kind]
        if near:
            labels.append(kind+"_near")
        if group.endswith("/RO"):
            labels += ["RO_"+k for k in labels]
        events.append((labels,a[3],b[3]))
    if len(old)!=len(new):
        raise ValueError("row count changed")
    results = {}
    for cut in range(35,101):
        stats = defaultdict(Counter)
        for labels,base,score in events:
            for label in labels:
                s = stats[label]
                s["n"] += 1
                s["base"] += base>=.35
                s["qc3"] += score>=cut/100
                s["added"] += base<.35 and score>=cut/100
                s["lost"] += base>=.35 and score<cut/100
        results[str(cut)] = stats
    return results


def run(candidate, sweep=False):
    import gc
    import cv2

    sys.path.insert(0, str(V3))
    from tsr_training_guard import training_lease
    import torch
    from ultralytics import YOLO

    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    training, excluded = exclusions(RUN)
    audit = defaultdict(Counter)
    seen = set()
    jobs = list(panels(excluded, seen, audit))
    if any(not audit[s + "/RO"]["selected"] for s in ["native", "external"]):
        raise ValueError("no independent RO samples")
    jobs.extend(validation(excluded, seen, audit))
    report = dict(
        audit=audit,
        training_hashes=len(training),
        excluded_hashes=len(excluded),
        training_digest=digest(json.dumps(sorted(training)).encode()),
        cohort=digest(json.dumps([(g, k, t, e) for g, p, k, t, e in jobs]).encode()),
        baseline_sha256=BASE_SHA,
        candidate_sha256=candidate,
        names=NAMES,
    )
    with training_lease(), torch.inference_mode():
        if not torch.cuda.is_available():
            raise RuntimeError("GPU required")
        torch.cuda.set_per_process_memory_fraction(0.64)
        for arm, path, expected in [
            ("baseline", BASE, BASE_SHA),
            ("candidate", RUN / "best.pt", sha(candidate)),
        ]:
            blob = path.read_bytes()
            if digest(blob) != expected:
                raise ValueError(arm + " weight SHA mismatch")
            local = Path(arm + ".pt")
            local.write_bytes(blob)
            del blob
            net = YOLO(str(local))
            if net.task != "detect" or net.names != dict(enumerate(NAMES)):
                raise ValueError("detector class mismatch")
            report[arm] = (score_curve if sweep else evaluate)(net, jobs)
            del net
            gc.collect()
            torch.cuda.empty_cache()
    if sweep:
        report["curve"] = paired_curve(report.pop("baseline"),report.pop("candidate"))
    return report


def remote(candidate, sweep=False):
    with tempfile.TemporaryDirectory(prefix="qc3-holdout-") as tmp, redirect_stdout(
        sys.stderr
    ):
        os.chdir(tmp)
        for (
            key
        ) in "HOME TMPDIR YOLO_CONFIG_DIR MPLCONFIGDIR XDG_CACHE_HOME HF_HOME TORCH_HOME CUDA_CACHE_PATH TRITON_CACHE_DIR TORCHINDUCTOR_CACHE_DIR".split():
            os.environ[key] = tmp
        for key in "OMP OPENBLAS MKL NUMEXPR BLIS".split():
            os.environ[key + "_NUM_THREADS"] = "1"
        os.environ.update(
            HF_HUB_OFFLINE="1",
            YOLO_OFFLINE="true",
            YOLO_AUTOINSTALL="false",
            OPENCV_OPENCL_RUNTIME="disabled",
            CUDA_CACHE_DISABLE="1",
        )
        return run(candidate,sweep)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument(
        "--weight", required=True, choices=[(RUN / "best.pt").as_posix()]
    )
    parser.add_argument("--sha256", required=True, type=sha)
    parser.add_argument("--output", default="qc3-holdout.json")
    parser.add_argument("--sweep", action="store_true")
    args = parser.parse_args()
    if not args.directory.is_dir() or not re.fullmatch(
        r"[A-Za-z0-9_-]+\.json", args.output
    ):
        parser.error("expected private directory and JSON basename")
    out = args.directory / args.output
    if out.exists():
        raise FileExistsError(out)
    source = Path(__file__).read_text(encoding="utf8")
    code = source + f"\nprint(json.dumps(remote({args.sha256!r},{args.sweep!r}),allow_nan=False))"
    result = subprocess.run(
        ["ssh", "-T", "root@10.2.248.34", "/opt/ad_mining/venv/bin/python -B -"],
        input=code.encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    report = json.loads(result.stdout)
    if (
        report["candidate_sha256"] != args.sha256
        or report["baseline_sha256"] != BASE_SHA
        or not (report["curve"] if args.sweep else report["baseline"] and report["candidate"])
    ):
        raise ValueError("unexpected response")
    data = json.dumps(report, indent=2, allow_nan=False)
    with out.open("x", encoding="utf8") as f:
        f.write(data + "\n")


if __name__ == "__main__" and "__file__" in globals() and __file__ != "<stdin>":
    main()
