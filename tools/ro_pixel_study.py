"""Read-only CPU replay of fixed first materials. No image export."""
import hashlib
import json
import os
from pathlib import Path
import sys


def metrics(image, decoded, bbox):
    import cv2
    import numpy as np

    x, y, r, b = map(round, bbox)
    h, w = image.shape[:2]
    x, y, r, b = max(x, 0), max(y, 0), min(r, w), min(b, h)
    dx, dy = int(.15*(r-x)), int(.15*(b-y))
    l, t = max(0, x-dx), max(0, y-dy)
    outer = cv2.cvtColor(decoded[t:b+dy, l:r+dx], cv2.COLOR_BGR2GRAY)
    inside = np.zeros(outer.shape, bool)
    inside[y+dy-t:b-dy-t, x+dx-l:r-dx-l] = True
    p = max(2, int(.08*(r-x)))

    def center(a):
        return cv2.cvtColor(a[y+p:b-p, x+p:r-p], cv2.COLOR_BGR2GRAY).mean()

    return dict(edge=float(outer[inside].mean()-outer[~inside].mean()),
                bright=float(center(decoded)-center(image)))


def check(image, candidate, obj, jpeg=True):
    import cv2
    from tsr_engine import check_frame

    if jpeg:
        ok, data = cv2.imencode(".jpg", candidate, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not ok:
            raise ValueError("JPEG encode")
        candidate = cv2.imdecode(data, cv2.IMREAD_COLOR)
    status, (record,) = check_frame(image, candidate, [obj])
    return dict(ok=status == "unchecked" and record["reason"] == "model_unavailable",
                reason=record.get("pixel_check", {}).get("reason", record["reason"]),
                **metrics(image, candidate, obj["bbox"]))


def adjust(candidate, mask, delta):
    import cv2
    import numpy as np

    # Taper only the exposure correction over the outer two pixels.
    distance = cv2.distanceTransform(np.pad(mask.astype("uint8"), 1), cv2.DIST_L2, 3)
    weight = np.minimum(1., distance[1:-1, 1:-1] / 2)
    candidate[mask] = np.clip(np.rint(candidate[mask] + delta*weight[mask, None]), 0, 255)


def study(image, box, adjacent, shape, asset):
    import cv2
    import numpy as np
    from tsr_sign_render import render_sign
    from tsr_shape_guard import protect_neighbors

    candidate, info = render_sign(image, box, asset, shape, neighbors=adjacent)
    if not info["ok"]:
        return dict(raw=False, error=info["reason"])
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
        return dict(raw=False, error="neighbor_or_empty")
    obj = dict(bbox=bbox, scene_shape=shape)
    delivered = image.copy()
    patch = delivered[y:b, x:r]
    patch[safe] = layer[safe]
    raw = check(image, delivered, obj, False)
    base = check(image, delivered, obj)
    result = dict(raw=raw["ok"], before=raw, base=base, final=base)
    if raw["ok"] or base["ok"] or not base["reason"].startswith(("Gate2_", "Gate3_")):
        return result
    left, top, right, bottom = map(round, box)
    yy, xx = np.ogrid[y:b, x:r]
    mask = safe & (xx >= left) & (xx < right) & (yy >= top) & (yy < bottom)
    if not mask.any():
        return result
    # A new candidate must leave every source pixel outside the input box intact.
    result["trimmed"] = int((safe & ~mask).sum())
    patch[~mask] = image[y:b, x:r][~mask]
    e, d = base["edge"], base["bright"]
    driver = e if abs(e) >= abs(d) else d
    delta = -np.sign(driver)*min(24, max(6, round((abs(driver)-34)*1.25)))
    adjust(patch, mask, delta)
    if not np.array_equal(patch[~mask], image[y:b, x:r][~mask]):
        raise ValueError("outside mask")
    attempt = check(image, delivered, obj)
    result.update(delta=int(delta), attempt=attempt)
    if attempt["ok"]:
        result["final"] = attempt
    return result


def run(rows):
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
        box, shape = row["box"], row["shape"]
        yield dict(index=row["index"], sha=row["sha"], box=box, shape=shape,
                   **study(image, box, neighbors(row, box), shape, assets[shape]))


def summary(rows, results):
    from collections import Counter
    counts = Counter()
    for primary in (False, True):
        pairs = [(a, b) for a, b in zip(rows, results) if not primary or a["primary"]]
        frames = {}
        for key in ("raw", "base", "final"):
            good = [b for a, b in pairs if (b["raw"] if key == "raw" else b.get(key, {}).get("ok"))]
            frames[key] = {b["sha"] for b in good}
            counts[f"{primary}/{key}"] = (len(good), len(frames[key]))
        for prev, new in (("raw", "base"), ("base", "final")):
            counts[f"{primary}/{prev}->{new}"] = (len(frames[new]-frames[prev]),
                                                 len(frames[prev]-frames[new]))
    for a, b in zip(rows, results):
        counts["mismatch"] += a["pixel"] != b["raw"]
        if "base" not in b:
            counts["error"] += 1
            continue
        counts["jpeg_loss"] += b["raw"] and not b["base"]["ok"]
        counts["jpeg_gain"] += not b["raw"] and b["base"]["ok"]
        counts["attempts"] += "attempt" in b
        counts["damage"] += b["base"]["ok"] and not b["final"]["ok"]
        if not a["pixel"]:
            for key in ("before", "base"):
                m = b[key]
                e, d = abs(m["edge"]), abs(m["bright"])
                counts[f"{key}/{e>38}/{d>38}"] += 1
                counts[f"{key}/near"] += 38 < max(e, d) <= 43
                counts[key+"/"+m["reason"].split("_")[0]] += 1
    return dict(counts)



def local(directory):
    import subprocess
    rows = json.loads((directory / "replay570.json").read_bytes())
    helper = Path(__file__).with_name("ro_shape_render.py").read_bytes()
    src = helper.split(b'if __name__ ==')[0] + Path(__file__).read_bytes()
    command = ("/opt/ad_mining/venv/bin/python -B -c "
               f"'import sys;exec(sys.stdin.buffer.read({len(src)}))'")
    output = subprocess.check_output(["ssh", "root@10.2.248.34", command],
                                     input=src + json.dumps(rows).encode())
    results = json.loads(output)
    if len(results) != 570 or len(rows) != len(results) or any(
            a[k] != b[k] for a, b in zip(rows, results)
            for k in ("index", "sha", "box", "shape")):
        raise ValueError("misaligned")
    print(summary(rows, results))
    (directory / "pixel-study.json").write_bytes(output)


if __name__ == "__main__":
    if len(sys.argv) == 2:
        sys.exit(local(Path(sys.argv[1])))
    os.environ.update(CUDA_VISIBLE_DEVICES="", OPENCV_OPENCL_RUNTIME="disabled",
                      OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    print(json.dumps(list(run(json.loads(sys.stdin.buffer.read())))))
