"""Offline stdin replay. Run only against the reviewed CPU tools snapshot."""
import hashlib
import json
import os
from pathlib import Path
import sys

ASSETS = dict(circle="speed_limit_50.png", square="ro_road_sign_f06.png",
              triangle="warning_slippery.png")


def neighbors(row, box):
    others = row["all_boxes"].copy()
    others.remove(box)
    return others


def trial(image, box, adjacent, shape, asset):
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
    status, records = check_frame(image, delivered, [dict(bbox=bbox, scene_shape=shape)])
    reason = records[0]["reason"]
    pixel = status == "unchecked" and reason == "model_unavailable"
    return dict(stage="pixel" if pixel else "protected", status=status, reason=reason)


def replay(rows):
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    cv2.setRNGSeed(1229)
    np.random.seed(1229)
    sys.path.insert(0, "/opt/ue5_synth/tools")
    import auto_qc
    import quality_contract
    auto_qc._get_model = quality_contract._get_model = lambda: None
    from tsr_shape_guard import allowed_material, is_single_sign
    from pipeline6 import _guess_asset_shape
    assets = {}
    for shape, name in ASSETS.items():
        path = Path("/data/tsr_library_v2/RO") / name
        a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if not (allowed_material(path) and is_single_sign(a) and _guess_asset_shape(a) == shape):
            raise ValueError(shape)
        assets[shape] = a
    for row in rows:
        data = Path(row["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha"]:
            raise ValueError("SHA mismatch")
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("decode failed")
        for box in row["boxes"]:
            adjacent = neighbors(row, box)
            for shape, asset in assets.items():
                yield dict(sha=row["sha"], box=box, shape=shape,
                           **trial(image, box, adjacent, shape, asset))


def summarize(rows, results):
    from collections import Counter
    attempts = iter(results)
    solutions, rejected, stages = Counter(), Counter(), Counter()
    for row in rows:
        for box in row["boxes"]:
            hits, reasons = [], []
            for shape in ASSETS:
                item = next(attempts, None)
                if not item or (item["sha"], item["box"], item["shape"]) != (row["sha"], box, shape):
                    raise ValueError("missing or misaligned trial")
                stages[item["stage"]] += 1
                if item["stage"] == "pixel":
                    hits.append(shape)
                reasons.append(item["reason"])
            solutions["+".join(hits) or "none"] += 1
            if not hits:
                rejected.update(reasons)
    if next(attempts, None) is not None:
        raise ValueError("extra trial")
    return dict(groups=len({r["group"] for r in rows}), frames=len(rows),
                boxes=sum(solutions.values()), solutions=solutions,
                rejected_attempts=rejected, stages=stages)


def local(directory):
    import subprocess
    rows = json.loads((directory / "subset.json").read_bytes())
    src = Path(__file__).read_bytes()
    command = ("/opt/ad_mining/venv/bin/python -B -c "
               f"'import sys;exec(sys.stdin.buffer.read({len(src)}))'")
    output = subprocess.check_output(["ssh", "root@10.2.248.34", command],
                                     input=src + json.dumps(rows).encode())
    print(json.dumps(summarize(rows, json.loads(output))))
    (directory / "render.json").write_bytes(output)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        sys.exit(local(Path(sys.argv[1])))
    os.environ.update(CUDA_VISIBLE_DEVICES="", OPENCV_OPENCL_RUNTIME="disabled",
                      OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    print(json.dumps(list(replay(json.loads(sys.stdin.buffer.read())))))
