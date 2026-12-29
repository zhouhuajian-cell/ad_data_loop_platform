"""Paired, offline QC3 replay. The SSH interpreter also receives both replay helpers."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from unittest.mock import patch

if "__file__" in globals():
    if __package__:
        from .ro_square_v2_replay import MODULES, KEYS, load_modules, replay, validate
    else:
        from ro_square_v2_replay import MODULES, KEYS, load_modules, replay, validate

BASE = "/opt/ad_mining/tsr_sign.pt"
BEST = "/data/models/tsr_sign_global/runs/qc-square-20261229/best.pt"
NAMES = "speed_limit prohibition warning mandatory guide signal crosswalk".split()
COHORT = "f48ef61f11d86e82dc83d1bea445dc2c851f5cb2189faaabf2a112dc64338171"


def identity(weight, sha256):
    if weight not in (BASE, BEST) or not re.fullmatch("[0-9a-f]{64}", sha256):
        raise ValueError("unexpected checkpoint or SHA256")
    return dict(
        path=weight,
        sha256=sha256,
        names=NAMES,
        crop=960,
        full=1280,
        conf=0.35,
        min_iou=0.5,
        device="cuda:0",
    )


class FixedModel:
    def __init__(self, net, path):
        if (
            net.task != "detect"
            or net.names != dict(enumerate(NAMES))
            or Path(net.ckpt_path).resolve(strict=True) != path.resolve(strict=True)
        ):
            raise ValueError("unexpected detector, class order or path")
        self.net = net

    def predict(self, image, *, conf, verbose, imgsz=960):
        if conf != 0.35 or imgsz not in (960, 1280):
            raise ValueError("unexpected inference settings")
        result = self.net.predict(
            image,
            conf=conf,
            verbose=False,
            imgsz=imgsz,
            device=0,
            save=False,
            half=False,
            iou=0.7,
        )
        if (
            str(self.net.predictor.device) != "cuda:0"
            or self.net.predictor.args.imgsz != imgsz
        ):
            raise RuntimeError("unexpected inference backend")
        return result

    __call__ = predict


def bind(model, info):
    import auto_qc
    import quality_contract
    import tsr_engine

    def get_model(*args, **kwargs):
        return model

    # check_frame currently imports auto_qc._get_model on each full-frame retry.
    auto_qc._get_model = quality_contract._get_model = tsr_engine._get_model = get_model
    auto_qc.SIGN_MODEL = quality_contract.SIGN_MODEL = info["path"]
    quality_contract.release_record = lambda *args: info


def evidence(record):
    if "context_error" in record or record["reason"] not in (
        "OK",
        "no_matching_detection",
        "pixel_check_failed",
    ):
        raise RuntimeError("invalid independent QC: " + record["reason"])
    return {
        key: record.get(key)
        for key in ("status", "reason", "model_check", "full_frame_check")
    }


def paired(job, model):
    import quality_contract
    import tsr_engine
    from tsr_square_qc import evaluate

    check = tsr_engine.check_frame
    captured = []

    def capture(original, delivered, objects):
        result = check(original, delivered, objects)
        captured.append((original, result[1][0]))
        return result

    # v2 replay captures this same result for evaluate and verifies both hashes.
    with patch.object(tsr_engine, "check_frame", capture):
        row = replay(job, model)
    ((image, record),) = captured
    bbox = job["ref"]["bbox"]
    obj = dict(bbox=bbox, scene_shape="square")
    # Original pixels have no synthetic edit. Only bypass the edit gate here.
    with patch.object(
        quality_contract, "qc_check", return_value=(True, {"passed": True})
    ):
        _, (control,) = check(image, image, [obj])
    original = evidence(control)
    location = evaluate(image, obj, control, model, [])
    original.update(
        {k: location[k] for k in ("location", "class_id", "confidence", "iou")}
    )
    row.update(evidence(record), bbox=bbox, original=original)
    return row


def run(payload, platform):
    sys.path.insert(0, "/opt/ue5_synth/tools")
    sys.path.append("/data/models/tsr_sign_global/runs/v4-rc3-20261226")
    import perception_pipeline

    perception_pipeline.service_endpoint = lambda: None
    import perception_rpc
    import torch
    import cv2
    from tsr_training_guard import training_lease

    def deny(event, args):
        if event == "socket.connect":
            raise RuntimeError("offline replay")

    sys.addaudithook(deny)
    if perception_rpc.endpoint() or not torch.cuda.is_available():
        raise RuntimeError("requires isolated local GPU")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    info = identity(payload["weight"], payload["sha256"])
    path = Path(info["path"])

    def verify():
        if (
            not path.is_file()
            or hashlib.sha256(path.read_bytes()).hexdigest() != info["sha256"]
        ):
            raise ValueError("checkpoint SHA256 mismatch")

    with training_lease(), torch.inference_mode():
        torch.cuda.set_per_process_memory_fraction(0.64)
        from ultralytics import YOLO

        verify()
        model = FixedModel(YOLO(str(path)), path)
        verify()
        load_modules(payload["sources"])
        bind(model, info)
        for job in payload["jobs"]:
            row = paired(job, model)
            row["model"] = info
            print(
                json.dumps(row, allow_nan=False, default=lambda v: v.item()),
                file=sys.__stdout__,
                flush=True,
            )


def check_row(row, ref, info):
    validate({k: row[k] for k in (*KEYS, "status", "pixel", "square_qc")}, ref)
    if (
        row["model"] != info
        or row["bbox"] != ref["bbox"]
        or row["pixel"] != ref["pixel"]
        or row["square_qc"]["location"] == "unavailable"
        or row["original"]["location"] not in ("original", "wide", "missing")
    ):
        raise ValueError("invalid paired evidence")
    for record in (row, row["original"]):
        evidence(record)
        for key in ("model_check", "full_frame_check"):
            hit = record[key]
            if hit is not None and not (
                type(hit["class_id"]) is int
                and 0 <= hit["class_id"] < 7
                and 0.35 <= hit["confidence"] <= 1
                and 0 <= hit["iou"] <= 1
            ):
                raise ValueError("invalid detector evidence")


def jobs_for(directory):
    if __package__:
        from .ro_square_qc import cohort
    else:
        from ro_square_qc import cohort
    jobs = cohort(
        *(
            json.loads((directory / name).read_bytes())
            for name in ("replay570.json", "multi-platform.json")
        )
    )
    if hashlib.sha256(json.dumps(jobs, sort_keys=True).encode()).hexdigest() != COHORT:
        raise ValueError("unexpected historical cohort")
    for job in jobs:
        ref = job["ref"]
        if ref["rc10m"] is not (
            ref["conf"] is not None and ref["conf"] >= 0.89 and ref["iou"] >= 0.5
        ):
            raise ValueError("RC10M mismatch")
    return jobs


def source():
    here = Path(__file__)
    return b"\n".join(
        p.read_bytes()
        for p in (
            here.with_name("ro_jpeg_model.py"),
            here.with_name("ro_square_v2_replay.py"),
            here,
        )
    )


def main(directory, weight, sha256, output):
    info = identity(weight, sha256)
    if not re.fullmatch(r"[\w.-]+\.json", output):
        raise ValueError("expected local JSON filename")
    out = directory / output
    if out.exists():
        raise FileExistsError(out)
    jobs = jobs_for(directory)
    sources = {
        name: Path(__file__).with_name(name + ".py").read_text(encoding="utf8")
        for name in MODULES
    }
    src = source()
    cmd = (
        "/opt/ad_mining/venv/bin/python -B -c "
        f"'import sys;exec(sys.stdin.buffer.read({len(src)}));remote(True)'"
    )
    payload = dict(jobs=jobs, sources=sources, weight=weight, sha256=sha256)
    reply = subprocess.run(
        ["ssh", "root@10.2.248.34", cmd],
        input=src + json.dumps(payload, allow_nan=False).encode(),
        stdout=subprocess.PIPE,
        check=True,
    )
    rows = [json.loads(line) for line in reply.stdout.splitlines()]
    for row, job in zip(rows, jobs, strict=True):
        check_row(row, job["ref"], info)
    data = json.dumps(rows, allow_nan=False)
    with out.open("x", encoding="utf8") as stream:
        stream.write(data)


if __name__ == "__main__" and "__file__" in globals():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--weight", required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", default="qc3-replay.json")
    main(**vars(parser.parse_args()))
