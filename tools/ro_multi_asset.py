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
    ok, encoded = cv2.imencode(".jpg", delivered, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise ValueError("JPEG encode")
    decoded = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    status, records = check_frame(image, decoded, [dict(bbox=bbox, scene_shape=shape)])
    record = records[0]
    metrics = record.get("pixel_check", {})
    passed = (status == "unchecked" and record["reason"] == "model_unavailable"
              and metrics.get("passed") is True)
    return dict(stage="pixel" if passed else "protected", status=status,
                reason=record["reason"], pixel_check=metrics, bbox=list(map(int, bbox)),
                margin=margin(metrics, bbox) if passed else None)


def margin(metrics, bbox):
    x, y, r, b = map(int, bbox)
    fill = metrics["fill"]
    terms = [(metrics["contour_w"] / (r-x) - .55) / .45,
             (metrics["contour_h"] / (b-y) - .55) / .45,
             min(fill - .30, 1.05 - fill) / .375]
    for key in ("edge_jump", "bright_diff"):
        if key in metrics:
            terms.append(1 - abs(metrics[key]) / 38)
    return min(terms)


def select(pool, fixed, direction):
    first = next(item for item in pool if item[1] == fixed)
    selected = [first]
    seen = {first[0]}
    for item in sorted(pool):
        digest, name, orient, image = item
        if digest not in seen and orient == direction:
            selected.append(item)
            seen.add(digest)
            if len(selected) == 5:
                break
    return selected


def library():
    import cv2
    from tsr_shape_guard import allowed_material, is_single_sign, asset_triangle_orientation
    from pipeline6 import _guess_asset_shape
    pools = {s: [] for s in ASSETS}
    for path in sorted(Path("/data/tsr_library_v2/RO").glob("*.png")):
        if path.is_symlink() or not allowed_material(path):
            continue
        a = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
        if not is_single_sign(a):
            continue
        shape = _guess_asset_shape(a)
        if shape in pools:
            orient = asset_triangle_orientation(a) if shape == "triangle" else None
            if shape == "triangle" and not orient:
                continue
            digest = hashlib.sha256(str(a.shape).encode() + a.tobytes()).hexdigest()
            pools[shape].append((digest, path.name, orient, a))
    return pools


def winner(attempts):
    return max((i for i, a in enumerate(attempts) if a["stage"] == "pixel"),
               key=lambda i: attempts[i]["margin"], default=None)


def replay(rows):
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    sys.path.insert(0, "/opt/ue5_synth/tools")
    import auto_qc
    import quality_contract
    auto_qc._get_model = quality_contract._get_model = lambda: None
    from tsr_shape_guard import source_triangle_orientation
    pools = library()
    for row in rows:
        data = Path(row["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha"]:
            raise ValueError("SHA mismatch")
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        if image is None:
            raise ValueError("decode failed")
        box, shape = row["box"], row["shape"]
        adjacent = neighbors(row, box)
        direction = source_triangle_orientation(image, box) if shape == "triangle" else None
        attempts = []
        for digest, name, orient, asset in select(pools[shape], ASSETS[shape], direction):
            cv2.setRNGSeed(1229)
            np.random.seed(1229)
            result = trial(image, box, adjacent, shape, asset)
            result.setdefault("pixel_check", None)
            attempts.append(dict(asset=name, digest=digest, direction=orient, **result))
        best = winner(attempts)
        yield dict(index=row["index"], sha=row["sha"], box=box, shape=shape,
                   source_direction=direction, attempts=attempts, best=best, pixel=best is not None)


def failure(attempts):
    # Attribute a box once to its furthest reached gate.
    def gate(a):
        reason = (a["pixel_check"] or {}).get("reason", a["reason"])
        return reason.split("_")[0] if reason.startswith("Gate") else reason
    return max(map(gate, attempts), key=lambda g: {"Gate1": 1, "Gate2": 2, "Gate3": 3}.get(g, 0))


def summarize(rows, results):
    from collections import Counter
    for primary in (False, True):
        subset = [b for a, b in zip(rows, results) if not primary or a["primary"]]
        for n in (1, 5):
            hits, failures = [], Counter()
            for row in subset:
                attempts = row["attempts"][:n]
                if winner(attempts) is None:
                    failures[failure(attempts)] += 1
                else:
                    hits.append(row["sha"])
            print("primary" if primary else "all", n, len(subset), len(hits),
                  len(set(hits)), failures)


def local(directory):
    import subprocess
    rows = json.loads((directory / "replay570.json").read_bytes())
    src = Path(__file__).read_bytes()
    command = ("/opt/ad_mining/venv/bin/python -B -c "
               f"'import sys;exec(sys.stdin.buffer.read({len(src)}))'")
    output = subprocess.check_output(["ssh", "root@10.2.248.34", command],
                                     input=src + json.dumps(rows).encode())
    results = json.loads(output)
    if len(rows) != 570 or len(results) != len(rows) or any(
            a[k] != b[k] for a, b in zip(rows, results) for k in ("index", "sha", "box", "shape")):
        raise ValueError("misaligned results")
    (directory / "multi.json").write_bytes(output)
    summarize(rows, results)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        sys.exit(local(Path(sys.argv[1])))
    os.environ.update(CUDA_VISIBLE_DEVICES="", OPENCV_OPENCL_RUNTIME="disabled",
                      OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    print(json.dumps(list(replay(json.loads(sys.stdin.buffer.read()))), allow_nan=False))
