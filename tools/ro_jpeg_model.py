"""Single-object JPEG replay over SSH, returning metadata only."""

from contextlib import redirect_stdout
import subprocess
import tempfile
import hashlib
import json
import os
from pathlib import Path
import sys

ASSETS = dict(
    circle="speed_limit_50.png",
    square="ro_road_sign_f06.png",
    triangle="warning_slippery.png",
)


def neighbors(row, box):
    others = row["all_boxes"].copy()
    others.remove(box)
    return others


def trial(image, box, adjacent, shape, asset, platform=False):
    import cv2
    import numpy as np
    from tsr_sign_render import render_sign
    from tsr_shape_guard import protect_neighbors
    from tsr_engine import check_frame

    candidate, info = render_sign(image, box, asset, shape, neighbors=adjacent)
    if not info["ok"]:
        return dict(stage="source", reason=info["reason"])
    bbox = info["bbox"]
    roi = list(map(int, info.get("blend_bbox", bbox)))
    x, y, r, b = roi
    layer = candidate[y:b, x:r]
    changed = np.any(layer != image[y:b, x:r], axis=2)
    safe = protect_neighbors(changed, roi, box, adjacent)
    if safe is not None and info.get("face_hull") and (changed & ~safe).any():
        face = np.zeros_like(changed, dtype=np.uint8)
        cv2.fillConvexPoly(face, np.int32(info["face_hull"]), 1)
        if (changed & ~safe & (face > 0)).any():
            safe = None
    if safe is None or not safe.any():
        return dict(stage="render", reason="neighbor_or_empty")
    delivered = image.copy()
    delivered[y:b, x:r][safe] = layer[safe]
    ok, encoded = cv2.imencode(".jpg", delivered, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise ValueError("JPEG encode")
    final = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if platform:
        bbox = [round(float(v), 1) for v in bbox]
    status, records = check_frame(image, final, [dict(bbox=bbox, scene_shape=shape)])
    record = records[0]
    return dict(
        stage="jpeg",
        final=encoded.tobytes() if platform else final,
        bbox=bbox if platform else list(map(int, bbox)),
        pixel=record.get("pixel_check", {}).get("passed"),
        status=status,
        reason=record["reason"],
    )


def match(hits, target, iou):
    pairs = [
        (float(h["score"]), float(iou(target, list(map(int, h["box"]))))) for h in hits
    ]
    score, overlap = max(pairs, key=lambda p: (p[1] >= 0.5, *p), default=(0.0, 0.0))
    return dict(conf=score, iou=overlap, rc10m=score >= 0.89 and overlap >= 0.5)


ROOT = Path("/data/models/tsr_sign_global/runs")
HOME = ROOT / "rc10_1228"
ARM = HOME / "serial1/rc10m"
WEIGHT = "4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7"
POLICY = "acb72cb2299682801dd7c2bb4cdca99b7327ed579dd32b878277e33c0cd7ff2e"
VERSION = "rc10m-front-v1-" + WEIGHT[:12] + "-" + POLICY[:12]


def platform_check(raw, bbox, predict, verify):
    """Give the platform verifier a file path backed entirely by anonymous RAM."""
    import io
    import numpy as np
    from PIL import Image

    class Adapter:
        def infer(self, path, sha):
            if sha != hashlib.sha256(raw).hexdigest():
                raise ValueError("JPEG mismatch")
            with Image.open(io.BytesIO(raw)) as im:
                image = np.asarray(im.convert("RGB"))[:, :, ::-1].copy()
            return (
                [
                    dict(bbox=list(map(int, h["box"])), conf=float(h["score"]))
                    for h in predict(image, sha)
                ],
            )

    obj = dict(bbox=bbox)
    with os.fdopen(os.memfd_create("jpeg"), "wb") as stream:
        stream.write(raw)
        stream.flush()
        sha = verify(Adapter(), f"/proc/self/fd/{stream.fileno()}", [obj], 0.89)
    check = obj["rc10m_check"]
    return dict(
        jpeg_sha=sha, conf=check["confidence"], iou=check["iou"], rc10m=check["matched"]
    )


def run(rows, platform):
    sys.path[:0] = [
        str(ROOT / p)
        for p in (
            "rc10_1228/src",
            "tsr-recovery-rc8-20261227/pkg01",
            "tsr-single-rc9-20261227/src",
            "v4-rc5-20261227",
            "v4-rc3-20261226/rc4",
            "v4-rc3-20261226",
            "tsr-first-stage-20261227",
            "v3-ro-20261226",
        )
    ]
    from tsr_rc8_forward import infer
    from tsr_rc8_eval import attach, select
    from tsr_rc8_features import encoder
    from tsr_rc8_face import checked_heads
    from tsr_rc10_detector import Arm
    from tsr_training_guard import training_lease
    from tsr_country import digest
    from ultralytics import YOLO
    import torch, cv2, numpy as np

    sys.path.insert(0, "/opt/ue5_synth/tools")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    cv2.setRNGSeed(1229)
    np.random.seed(1229)
    from quality_contract import iou
    from perception_pipeline import service_endpoint

    if service_endpoint():
        raise RuntimeError("offline only")
    from tsr_shape_guard import allowed_material, is_single_sign
    from pipeline6 import _guess_asset_shape

    assets = {}
    root = Path("/data/tsr_library_v2/RO").resolve(strict=True)
    for row in rows:
        shape = row["shape"]
        name = row.get("asset", ASSETS[shape])
        key = (shape, name, row.get("digest"))
        if key in assets:
            continue
        path = material_path(root, name)
        if not allowed_material(path):
            raise ValueError("disallowed asset")
        a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if not is_single_sign(a) or _guess_asset_shape(a) != shape:
            raise ValueError("asset shape")
        if (
            "digest" in row
            and hashlib.sha256(str(a.shape).encode() + a.tobytes()).hexdigest()
            != row["digest"]
        ):
            raise ValueError("asset digest")
        assets[key] = a
    weights = ARM / "fit/fit/weights/best.pt"
    policy = ARM / "policy/policy.json"
    if digest(weights) != WEIGHT or digest(policy) != POLICY:
        raise ValueError("RC10M 模型或策略已变化，需要复核版本")
    state = json.loads(policy.read_bytes())
    params = dict(state["choice"]["params"], cut=0.001)
    heads = checked_heads(HOME / "heads1", state["face"])
    if not torch.cuda.is_available():
        raise RuntimeError("GPU unavailable")
    with training_lease(), torch.inference_mode():
        torch.cuda.set_per_process_memory_fraction(0.64)
        net = YOLO(str(weights))
        Arm("rc10m").check(net.model)
        enc = encoder("cuda")

        def predict(frame, sha):
            prediction = infer(net, frame, 1536, 0, "tiles")
            prediction.update(single_front=True, sha=sha)
            hits = attach([(frame, prediction)], enc, heads)[0]["hits"]
            return select(hits, params, WEIGHT)

        for row in rows:
            data = Path(row["path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != row["sha"]:
                raise ValueError("SHA mismatch")
            image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise ValueError("decode failed")
            box, shape = row["box"], row["shape"]
            asset = assets[shape, row.get("asset", ASSETS[shape]), row.get("digest")]
            if "attempt" in row:
                cv2.setRNGSeed(1229)
                np.random.seed(1229)
            result = trial(image, box, neighbors(row, box), shape, asset, platform)
            final = result.pop("final", None)
            if final is not None and platform:
                result.update(
                    platform_check(final, result["bbox"], predict, verify_render)
                )
            elif final is not None:
                result.update(match(predict(final, row["sha"]), box, iou))
            else:
                result.update(
                    pixel=None, status="not_run", rc10m=None, conf=None, iou=None
                )
            result["joint"] = bool(
                result["pixel"] and result["status"] == "passed" and result["rc10m"]
            )
            result.update(identity(row))
            print(
                json.dumps(result, allow_nan=False, default=lambda v: v.item()),
                file=sys.__stdout__,
                flush=True,
            )


def identity(row):
    keys = ("index", "sha", "box", "shape")
    if "attempt" in row:
        keys += ("asset", "attempt", "best")
    return {k: row[k] for k in keys}


def material_path(root, name):
    path = root / name
    if (
        Path(name).name != name
        or path.is_symlink()
        or path.resolve(strict=True).parent != root
        or not path.is_file()
    ):
        raise ValueError("invalid RO material")
    return path


def multi_rows(source, plans):
    jobs = []
    squares = set()
    for row, plan in zip(source, plans, strict=True):
        if identity(row) != identity(plan):
            raise ValueError("manifest mismatch")
        trials = plan["attempts"]
        best = plan["best"]
        if best is not None and (
            type(best) is not int
            or not 0 <= best < len(trials)
            or trials[best]["stage"] != "pixel"
        ):
            raise ValueError("invalid best")
        square = row["primary"] is True and row["shape"] == "square"
        if square:
            names = tuple(t["asset"] for t in trials)
            if len(names) != 5 or len(set(names)) != 5 or names[0] != ASSETS["square"]:
                raise ValueError("square assets")
            squares.add(names)
        for i, t in enumerate(trials):
            if square or i == best:
                jobs.append(
                    dict(
                        row,
                        asset=t["asset"],
                        digest=t["digest"],
                        attempt=i,
                        best=i == best,
                    )
                )
    if (
        len(source),
        len({r["index"] for r in source}),
        len(squares),
        sum(j["best"] for j in jobs),
        len(jobs),
    ) != (570, 570, 1, 421, 621):
        raise ValueError("multi cohort")
    return jobs


def summarize_multi(results, source):
    """Count distinct targets, requiring both gates on one trial for joint."""
    primary = {x["index"] for x in source if x["primary"]}
    chosen = [x for x in results if x["best"]]
    squares = [x for x in results if x["index"] in primary and x["shape"] == "square"]

    def counts(rows):
        return {
            name: len({x["index"] for x in rows if predicate(x)})
            for name, predicate in {
                "targets": lambda x: True,
                "pixel": lambda x: x["pixel"],
                "qc": lambda x: x["status"] == "passed",
                "rc10m": lambda x: x["rc10m"],
                "joint": lambda x: x["joint"],
            }.items()
        }

    return {
        "best": counts(chosen),
        "primary_best": counts([x for x in chosen if x["index"] in primary]),
        "square_best": counts([x for x in squares if x["best"]]),
        "square_any": counts(squares),
        "square_fixed": {
            name: counts([x for x in squares if x["asset"] == name])
            for name in sorted({x["asset"] for x in squares})
        },
    }


def remote(platform):
    with tempfile.TemporaryDirectory(prefix="ro-jpeg-model-") as tmp:
        os.chdir(tmp)
        for key in (
            "HOME",
            "TMPDIR",
            "YOLO_CONFIG_DIR",
            "MPLCONFIGDIR",
            "XDG_CACHE_HOME",
            "HF_HOME",
            "TORCH_HOME",
            "CUDA_CACHE_PATH",
        ):
            os.environ[key] = tmp
        for key in ("OMP", "OPENBLAS", "MKL", "NUMEXPR", "BLIS"):
            os.environ[key + "_NUM_THREADS"] = "1"
        os.environ.update(
            HF_HUB_OFFLINE="1",
            YOLO_OFFLINE="true",
            YOLO_AUTOINSTALL="false",
            OPENCV_OPENCL_RUNTIME="disabled",
            CUDA_CACHE_DISABLE="1",
        )
        with redirect_stdout(sys.stderr):
            run(json.load(sys.stdin), platform)


def local(directory, platform=False, multi=False, paired=False):
    multi = multi or paired
    platform = platform or multi
    source = json.loads((directory / "replay570.json").read_bytes())
    rows = [x for x in source if x["primary"] is True]
    if (len(rows), len({x["sha"] for x in rows}), len({x["index"] for x in rows})) != (
        198,
        190,
        198,
    ):
        raise ValueError("wrong cohort")
    if multi:
        rows = multi_rows(source, json.loads((directory / "multi.json").read_bytes()))
    if paired:
        existing = json.loads((directory / "multi-platform.json").read_bytes())
        if [identity(r) for r in existing] != [identity(r) for r in rows]:
            raise ValueError("multi-platform replay incomplete")
        known = {r["index"] for r in existing if r["attempt"] == 0}
        rows = []
        for row, plan in zip(source, json.loads((directory / "multi.json").read_bytes()), strict=True):
            first = plan["attempts"][0]
            if first["asset"] != ASSETS[row["shape"]]:
                raise ValueError("unexpected baseline material")
            if first["stage"] == "pixel" and row["index"] not in known:
                rows.append(dict(row, asset=first["asset"], digest=first["digest"], attempt=0, best=False))
    src = Path(__file__).read_bytes()
    if platform:
        import inspect
        from rc10m_loop import verify_render

        src += b"\n" + inspect.getsource(verify_render).encode()
    command = (
        "/opt/ad_mining/venv/bin/python -B -c "
        f"'import sys;exec(sys.stdin.buffer.read({len(src)}));remote({platform})'"
    )
    out = directory / ("jpeg-platform.json" if platform else "jpeg-model.json")
    if multi:
        out = directory / ("paired-fixed.json" if paired else "multi-platform.json")
        if out.exists():
            raise FileExistsError(out)
    results = []
    with subprocess.Popen(
        ["ssh", "root@10.2.248.34", command],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:
        proc.stdin.write(src + json.dumps(rows).encode())
        proc.stdin.close()
        for line in proc.stdout:
            result = json.loads(line)
            if identity(result) != identity(rows[len(results)]):
                raise ValueError("identity mismatch")
            results.append(result)
            out.write_bytes(json.dumps(results, allow_nan=False).encode())
        if proc.wait() or len(results) != len(rows):
            raise RuntimeError(f"incomplete replay {len(results)}")
    if multi and not paired:
        print(json.dumps(summarize_multi(results, source), indent=2))
    print({k: sum(x[k] is True for x in results) for k in ("pixel", "rc10m", "joint")})
    from collections import Counter

    print(Counter(x["status"] for x in results), Counter(x["reason"] for x in results))


if __name__ == "__main__" and "__file__" in globals():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--platform", action="store_true")
    parser.add_argument("--multi", action="store_true")
    parser.add_argument("--paired", action="store_true")
    args = parser.parse_args()
    local(args.directory, args.platform, args.multi, args.paired)
