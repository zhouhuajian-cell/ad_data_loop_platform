"""Offline paired square sign diagnostics. Only metadata crosses SSH."""

import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys


def cohort(source, trials):
    selected = [r for r in source if r["primary"] is True and r["shape"] == "square"]
    targets = {r["index"]: r for r in selected}
    if len(selected) != 50 or len(targets) != 50:
        raise ValueError("square targets")
    jobs = []
    names = {}
    for t in trials:
        r = targets.get(t["index"])
        if r is None:
            continue
        if any(t[k] != r[k] for k in ("sha", "box", "shape")) or t["stage"] != "jpeg":
            raise ValueError("identity")
        if names.setdefault(t["attempt"], t["asset"]) != t["asset"]:
            raise ValueError("asset order")
        jobs.append(dict(r, ref=t))
    if (
        len(jobs) != 250
        or set(names) != set(range(5))
        or len(set(names.values())) != 5
        or names[0] != "ro_road_sign_f06.png"
        or len({(j["index"], j["ref"]["asset"]) for j in jobs}) != 250
    ):
        raise ValueError("pairs")
    return jobs


def evidence(hits):
    def best(pool, key):
        return max(pool, key=lambda h: h[key], default=None)

    return dict(
        count=len(hits),
        top=best(hits, "conf"),
        closest=best(hits, "iou"),
        match=best([h for h in hits if h["iou"] >= 0.5], "conf"),
        at40=any(h["iou"] >= 0.4 and h["conf"] >= 0.35 for h in hits),
    )


def probe(net, image, box, pad_ratio):
    import cv2
    from quality_contract import iou

    left = top = 0
    sx = sy = 1
    params = {}
    if pad_ratio is None:
        params["imgsz"] = 1280
    else:
        x, y, r, b = box
        pad = int(max(r - x, b - y) * pad_ratio)
        left, top = max(0, math.floor(x) - pad), max(0, math.floor(y) - pad)
        image = image[top : math.ceil(b) + pad, left : math.ceil(r) + pad]
        h, w = image.shape[:2]
        scale = max(1.0, 320 / max(h, w))
        rw, rh = max(1, round(w * scale)), max(1, round(h * scale))
        image = cv2.resize(image, (rw, rh), interpolation=cv2.INTER_CUBIC)
        sx, sy = rw / w, rh / h
    result = {}
    for key, threshold in (("prod", 0.35), ("low", 0.01)):
        try:
            pred = net.predict(image, conf=threshold, verbose=False, **params)[0]
            hits = []
            for det in pred.boxes:
                x, y, r, b = det.xyxy[0].tolist()
                mapped = [x / sx + left, y / sy + top, r / sx + left, b / sy + top]
                hits.append(
                    dict(
                        box=mapped,
                        conf=det.conf.item(),
                        cls=int(det.cls.item()),
                        iou=float(iou(box, mapped)),
                    )
                )
            result[key] = evidence(hits)
            result[key]["imgsz"] = net.predictor.args.imgsz
        except Exception as exc:
            result[key] = dict(error=str(exc)[:160])
    return result


def classify(pair):
    for mode in ("prod", "low"):
        if any("error" in v[mode] for v in pair.values()):
            return "error"
    if pair["crop"]["prod"]["match"]:
        return "crop"
    if pair["full"]["prod"]["match"]:
        return "rescue"
    if any(v["low"]["match"] for v in pair.values()):
        return "low_score"
    if any(v["low"]["count"] for v in pair.values()):
        return "localization"
    return "none"


def run(rows, platform):
    sys.path.insert(0, "/opt/ue5_synth/tools")
    sys.path.append("/data/models/tsr_sign_global/runs/v4-rc3-20261226")
    import torch
    import cv2
    import numpy as np
    from tsr_training_guard import training_lease
    from perception_rpc import endpoint
    import perception_pipeline

    perception_pipeline.service_endpoint = lambda: None

    if endpoint() or not torch.cuda.is_available():
        raise RuntimeError("requires local GPU")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    with training_lease(), torch.inference_mode():
        torch.cuda.set_per_process_memory_fraction(0.64)
        import auto_qc
        import tsr_engine
        from quality_contract import iou

        net = auto_qc._get_model()
        path = Path(net.ckpt_path).resolve(strict=True)
        if path != Path(auto_qc.SIGN_MODEL).resolve(strict=True):
            raise ValueError("model mismatch")
        model = dict(
            path=str(path),
            sha=hashlib.sha256(path.read_bytes()).hexdigest(),
            names=net.names,
            task=net.task,
        )
        check = tsr_engine.check_frame

        def capture(*args):
            status, records = check(*args)
            capture.record = records[0]
            return status, records

        tsr_engine.check_frame = capture

        def pair(frame, target):
            return dict(
                crop=probe(net, frame, target, 0.35),
                full=probe(net, frame, target, None),
            )

        for job in rows:
            ref = job["ref"]
            data = Path(job["path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != job["sha"]:
                raise ValueError("original SHA")
            image = cv2.imdecode(np.frombuffer(data, np.uint8), 1)
            box = job["box"]
            asset = material_path(
                Path("/data/tsr_library_v2/RO").resolve(), ref["asset"]
            )
            cv2.setRNGSeed(1229)
            np.random.seed(1229)
            row = trial(
                image,
                box,
                neighbors(job, box),
                "square",
                cv2.imread(str(asset), -1),
                True,
            )
            raw = row.pop("final")
            target = row["bbox"]
            row.update(
                jpeg_sha=hashlib.sha256(raw).hexdigest(),
                record=capture.record,
                model=model,
                box_iou=float(iou(box, target)),
            )
            if any(row[k] != ref[k] for k in ("jpeg_sha", "bbox")):
                raise ValueError("render mismatch")
            row.update(
                {
                    k: ref[k]
                    for k in (
                        "index",
                        "sha",
                        "box",
                        "asset",
                        "attempt",
                        "shape",
                        "rc10m",
                    )
                }
            )
            final = cv2.imdecode(np.frombuffer(raw, np.uint8), 1)
            control = cv2.imdecode(
                cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 95])[1], 1
            )
            row.update(
                original=pair(image, target),
                rendered=pair(final, target),
                detection=pair(image, box),
                jpeg_control=pair(control, target),
                wide=probe(net, final, target, 1.5),
                original_wide=probe(net, image, target, 1.5),
            )
            row["device"] = str(net.predictor.device)
            for k in ("original", "rendered", "detection", "jpeg_control"):
                row[k + "_result"] = classify(row[k])
            row["result"] = (
                "pixel"
                if row["reason"] == "pixel_check_failed"
                else (
                    "error"
                    if capture.record.get("context_error")
                    or row["reason"] not in ("OK", "no_matching_detection")
                    else row["rendered_result"]
                )
            )
            row["reproduced"] = all(
                row[k] == ref[k] for k in ("pixel", "status", "reason")
            )
            print(
                json.dumps(row, allow_nan=False, default=lambda v: v.item()),
                file=sys.__stdout__,
                flush=True,
            )


def main(directory):
    def read(name):
        return json.loads((directory / name).read_bytes())

    jobs = cohort(read("replay570.json"), read("multi-platform.json"))
    out = directory / "square-qc.json"
    if out.exists():
        raise FileExistsError(out)
    # Reuse the original trial, material safeguards and isolated remote launcher.
    src = (
        Path(__file__).with_name("ro_jpeg_model.py").read_bytes()
        + b"\n"
        + Path(__file__).read_bytes()
    )
    cmd = (
        "/opt/ad_mining/venv/bin/python -B -c "
        f"'import sys;exec(sys.stdin.buffer.read({len(src)}));remote(True)'"
    )
    reply = subprocess.run(
        ["ssh", "root@10.2.248.34", cmd],
        input=src + json.dumps(jobs).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    rows = [json.loads(line) for line in reply.stdout.splitlines()]
    for row, job in zip(rows, jobs, strict=True):
        if any(
            row[k] != job["ref"][k]
            for k in ("index", "sha", "box", "asset", "jpeg_sha")
        ):
            raise ValueError("response mismatch")
    with out.open("x", encoding="utf8") as f:
        json.dump(rows, f, allow_nan=False)


if __name__ == "__main__" and "__file__" in globals():
    main(Path(os.environ["LOCALAPPDATA"]) / "TSR-PR/shape-1229")
