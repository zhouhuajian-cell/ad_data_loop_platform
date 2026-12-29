"""Replay square QC against byte-identical historical platform deliveries."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import types

KEYS = ("index", "sha", "box", "asset", "attempt", "jpeg_sha", "rc10m")
MODULES = ("tsr_square_defects", "tsr_square_qc")


def load_modules(sources):
    for name in MODULES:
        module = types.ModuleType(name)
        module.__file__ = name + ".py"
        sys.modules[name] = module
        exec(compile(sources[name], module.__file__, "exec"), vars(module))


def replay(job, model):
    import cv2
    import numpy as np
    import tsr_engine
    from tsr_square_defects import detect_defects
    from tsr_square_qc import evaluate
    from unittest.mock import patch

    ref = job["ref"]
    data = Path(job["path"]).read_bytes()
    if hashlib.sha256(data).hexdigest() != job["sha"]:
        raise ValueError("original SHA")
    original = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    asset = material_path(Path("/data/tsr_library_v2/RO").resolve(), ref["asset"])
    box = job["box"]
    check = tsr_engine.check_frame
    records = []

    def capture(*args):
        status, result = check(*args)
        records.extend(result)
        return status, result

    cv2.setRNGSeed(1229)
    np.random.seed(1229)
    with patch.object(tsr_engine, "check_frame", capture):
        row = trial(
            original,
            box,
            neighbors(job, box),
            "square",
            cv2.imread(str(asset), -1),
            True,
        )
    if row["stage"] != "jpeg" or row["bbox"] != ref["bbox"]:
        raise ValueError("render mismatch")
    raw = row["final"]
    if hashlib.sha256(raw).hexdigest() != ref["jpeg_sha"]:
        raise ValueError("JPEG mismatch")
    (record,) = records
    delivered = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    obj = dict(
        bbox=row["bbox"],
        source_bbox=box.copy(),
        scene_shape="square",
        material=ref["asset"],
        rc10m_check=dict(
            matched=ref["rc10m"], confidence=ref["conf"], iou=ref["iou"], cut=0.89
        ),
    )
    defects = detect_defects(original, delivered, obj)
    obj["square_qc"] = evaluate(delivered, obj, record, model, defects)
    return dict(
        {k: ref[k] for k in KEYS},
        status=row["status"],
        pixel=row["pixel"],
        square_qc=obj["square_qc"],
    )


def run(payload, platform):
    # ro_jpeg_model.remote invokes this entry point inside its temporary environment.
    sys.path.insert(0, "/opt/ue5_synth/tools")
    sys.path.append("/data/models/tsr_sign_global/runs/v4-rc3-20261226")
    import torch
    import cv2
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
        load_modules(payload["sources"])
        import auto_qc

        model = auto_qc._get_model()
        if model is None or Path(model.ckpt_path).resolve(strict=True) != Path(
            auto_qc.SIGN_MODEL
        ).resolve(strict=True):
            raise ValueError("model mismatch")
        for job in payload["jobs"]:
            row = replay(job, model)
            print(
                json.dumps(row, allow_nan=False, default=lambda v: v.item()),
                file=sys.__stdout__,
                flush=True,
            )


def validate(row, ref):
    if set(row) != {*KEYS, "status", "pixel", "square_qc"} or any(
        row[k] != ref[k] for k in KEYS
    ):
        raise ValueError("response mismatch")
    qc = row["square_qc"]
    if (
        qc["location"] not in ("original", "wide", "missing", "unavailable", "blocked")
        or qc["semantic"] not in ("unverified", "conflict")
        or qc["decision"]
        not in (
            "original_pass",
            "review_located",
            "review_missing",
            "review_defect",
            "blocked",
        )
        or not isinstance(qc["defects"], list)
        or not all(isinstance(v, str) for v in qc["defects"])
        or type(qc["class_id"]) not in (int, type(None))
        or any(
            type(qc[k]) not in (int, float, type(None)) for k in ("iou", "confidence")
        )
    ):
        raise ValueError("square_qc contract")


def main(directory, output_name="square-v2.json"):
    if __package__:
        from .ro_square_qc import cohort
    else:
        from ro_square_qc import cohort

    if Path(output_name).name != output_name or not output_name.endswith(".json"):
        raise ValueError("expected a local JSON filename")
    out = directory / output_name
    if out.exists():
        raise FileExistsError(out)
    jobs = cohort(
        json.loads((directory / "replay570.json").read_bytes()),
        json.loads((directory / "multi-platform.json").read_bytes()),
    )
    for job in jobs:
        ref = job["ref"]
        if type(ref["rc10m"]) is not bool or ref["rc10m"] != (
            ref["conf"] is not None and ref["conf"] >= 0.89 and ref["iou"] >= 0.5
        ):
            raise ValueError("RC10M mismatch")
    here = Path(__file__)
    sources = {
        name: here.with_name(name + ".py").read_text(encoding="utf8")
        for name in MODULES
    }
    src = here.with_name("ro_jpeg_model.py").read_bytes() + b"\n" + here.read_bytes()
    cmd = (
        "/opt/ad_mining/venv/bin/python -B -c "
        f"'import sys;exec(sys.stdin.buffer.read({len(src)}));remote(True)'"
    )
    payload = json.dumps(dict(jobs=jobs, sources=sources), allow_nan=False).encode()
    reply = subprocess.run(
        ["ssh", "root@10.2.248.34", cmd],
        input=src + payload,
        stdout=subprocess.PIPE,
        check=True,
    )
    rows = [json.loads(line) for line in reply.stdout.splitlines()]
    for row, job in zip(rows, jobs, strict=True):
        validate(row, job["ref"])
    data = json.dumps(rows, allow_nan=False)
    with out.open("x", encoding="utf8") as stream:
        stream.write(data)


if __name__ == "__main__" and "__file__" in globals():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output-name", default="square-v2.json")
    args = parser.parse_args()
    main(args.directory, args.output_name)
