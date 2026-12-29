"""CPU reference-based square defect probe. Train and audit in separate processes."""
import argparse
import hashlib
import inspect
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np

cv2.ocl.setUseOpenCL(False)
cv2.setNumThreads(1)


def features(asset, crop):
    h, w = crop.shape[:2]
    ref = cv2.resize(asset[:, :, :3], (w, h), interpolation=cv2.INTER_AREA)

    def normalize(im):
        a = cv2.resize(im, (40, 40)).astype(np.float32)
        a = cv2.GaussianBlur(a, (5, 5), 1)
        return (a - a.mean((0, 1))) / (a.std((0, 1)) + 12)

    a, b = normalize(ref), normalize(crop)
    error = np.abs(a - b).mean(2)
    yellow = lambda x: np.minimum(x[:, :, 1], x[:, :, 2]) - x[:, :, 0]
    excess = yellow(b) - yellow(a)
    result = []
    for field in (error, excess):
        for region in (field[5:-5, 5:-5], field[:5], field[-5:], field[:, :5], field[:, -5:]):
            result.extend([region.mean(), region.std(), region.max()])
    for axis in (0, 1):
        for x, y in ((a, b), (np.diff(a, axis=axis), np.diff(b, axis=axis))):
            u, v = x.mean(axis), y.mean(axis)
            result.append((u*v).mean() / (np.sqrt((u*u).mean()*(v*v).mean()) + .001))
    return list(map(float, result))


def artwork(seed):
    rng = np.random.default_rng(seed)
    board = np.full((96, 96, 3), rng.integers([115, 50, 0], [245, 155, 75]), np.uint8)
    white = (240, 240, 240)
    cv2.rectangle(board, (2, 2), (93, 93), white, 2)
    for y in range(14, 90, 14):
        cv2.putText(board, str(rng.integers(10000, 9999999)), (int(rng.integers(6, 24)), y),
                    cv2.FONT_HERSHEY_SIMPLEX, .42, white, int(rng.integers(1, 3)))
    y = int(rng.integers(18, 80))
    cv2.rectangle(board, (10, y), (86, y+6), (25, 22, 215), -1)
    return board


def examples(ids):
    for seed in ids:
        ref = artwork(seed)
        rng = np.random.default_rng(seed + 5000)
        for _ in range(8):
            w, h = map(int, rng.integers(22, 105, 2))
            bg = np.full_like(ref, rng.integers(20, 230, 3))
            shift = rng.uniform(-3, 3, (4, 2))
            corners = np.float32([[0, 0], [95, 0], [95, 95], [0, 95]])
            matrix = cv2.getPerspectiveTransform(corners, np.float32(corners + shift))
            y, x = np.indices((96, 96), dtype=np.float32)
            warped = cv2.remap(ref, x, y + np.float32(rng.uniform(5, 14)*np.sin(x/11)),
                               cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            cut = ref.copy()
            cut[:, :rng.integers(9, 31)] = bg[:, :1]
            old = ref.copy()
            cv2.arrowedLine(old, (12, 82), (80, 22), tuple(map(int, bg[0, 0])), 10)
            old = cv2.addWeighted(old, .75, ref, .25, 0)
            rim = ref.copy()
            rim[:rng.integers(5, 13)] = (20, 210, 235)
            gain = rng.uniform(.55, 1.16)
            sigma = rng.uniform(.3, 1.15)
            for label, face in enumerate((ref, warped, cut, old, rim)):
                image = cv2.warpPerspective(face, matrix, (96, 96), borderValue=tuple(map(int, bg[0, 0])))
                image = cv2.resize(cv2.convertScaleAbs(image, alpha=gain), (w, h), interpolation=cv2.INTER_AREA)
                image = cv2.GaussianBlur(image, (5, 5), sigma)
                jpg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 95])[1]
                yield features(ref, cv2.imdecode(jpg, 1)), label



def scores(model, rows):
    z = (np.asarray(rows) - model["mean"]) / model["scale"]
    return 1 / (1 + np.exp(-np.clip(z @ model["weights"] + model["bias"], -50, 50)))


def fit(rows, labels):
    x = np.asarray(rows)
    mean, scale = x.mean(0), x.std(0) + 1e-6
    z = (x - mean) / scale
    weights = np.zeros(x.shape[1])
    bias = 0.
    for _ in range(500):
        error = 1 / (1 + np.exp(-np.clip(z @ weights + bias, -50, 50))) - labels
        weights -= .2 * (z.T @ error / len(z) + .002 * weights)
        bias -= .2 * error.mean()
    return dict(mean=mean, scale=scale, weights=weights, bias=bias)


def train(folder):
    folder.mkdir()
    x, y = zip(*examples(range(120)))
    model = fit(x, np.array(y) > 0)
    path = folder / "model.npz"
    np.savez(path, **model)
    x, y = zip(*examples(range(120, 160)))
    y = np.array(y)
    s = scores(model, x)
    threshold = float(np.sort(s[y == 0])[303])
    report = dict(threshold=threshold, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                  dev_flags=[int(sum(s[y == i] > threshold)) for i in range(5)], cv=cv2.__version__)
    (folder / "freeze.json").write_text(json.dumps(report))
    print(report)


def extract(rows, name):
    global cv2, np
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    sys.path.insert(0, "/opt/ue5_synth/tools")
    root = Path("/data/tsr_library_v2/RO").resolve(strict=True)
    asset = cv2.imread(str(material_path(root, name)), cv2.IMREAD_UNCHANGED)
    result = []
    for row in rows:
        raw = Path(row["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != row["sha"]:
            raise ValueError("source SHA")
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 1)
        box = row["box"]
        cv2.setRNGSeed(1229)
        np.random.seed(1229)
        jpg, bbox = trial(im, box, neighbors(row, box), "square", asset, True)
        x, y, r, b = map(round, bbox)
        roi = cv2.imdecode(jpg, 1)[y:b, x:r]
        result.append([hashlib.sha256(jpg).hexdigest(), features(asset, roi)])
    print(json.dumps(result), file=sys.__stdout__)


def fetch(rows, name):
    import ro_jpeg_model as ref

    source = inspect.getsource
    trial_src = source(ref.trial).split("    final = cv2.imdecode")[0]
    trial_src = trial_src.replace("    from tsr_engine import check_frame", "")
    src = (
        "import os,sys,json,hashlib,tempfile\nfrom pathlib import Path\nfrom contextlib import redirect_stdout\n"
        "os.environ['CUDA_VISIBLE_DEVICES']=''\nROOT=Path("
        + repr(str(ref.ROOT).replace(chr(92), "/")) + ")\n"
        + source(ref.neighbors) + source(ref.material_path)
        + trial_src + "    return encoded, bbox\n"
        + source(features) + source(extract)
        + source(ref.run).split("    from tsr_rc8_forward")[0]
        + "    extract(rows,platform)\n"
        + source(ref.remote).split("            run(json.load")[0]
        + "            run(json.load(sys.stdin),platform)\nremote(" + repr(name) + ")\n"
    ).encode()
    cmd = f"/opt/ad_mining/venv/bin/python -B -c 'import sys;exec(sys.stdin.buffer.read({len(src)}))'"
    return json.loads(subprocess.check_output(
        ["ssh", "root@10.2.248.34", cmd], input=src + json.dumps(rows).encode()))


def audit(folder):
    import ro_square_visual as visual

    directory = folder.parent.parent
    frozen = json.loads((folder / "freeze.json").read_bytes())
    path = folder / "model.npz"
    if hashlib.sha256(path.read_bytes()).hexdigest() != frozen["sha256"]:
        raise ValueError("weights changed")
    rows = visual.targets(directory)
    if hashlib.sha256(json.dumps(rows).encode()).hexdigest() != "cb4015e59c4e294749157d9f3194a75324cf676557eebd0cab5d5225b3c187dd":
        raise ValueError("review source changed")
    hashes, x = zip(*fetch(rows, visual.NAMES[0]))
    if hashlib.sha256("".join(hashes).encode()).hexdigest() != "f7d5ad5398325568f9c676cb052de866f70cb70df1fdfd6926fe9dd9066904d0":
        raise ValueError("JPEG drift")
    with np.load(path) as model:
        s = scores(model, x)
    review = json.loads((directory / "square-visual.json").read_bytes())
    result = []
    for row, sha, score, label in zip(rows, hashes, s, review, strict=True):
        if (any(row[k] != label[k] for k in ("index", "sha", "box"))
                or label["jpeg_sha"] != sha or label["asset"] != visual.NAMES[0]):
            raise ValueError("review mismatch")
        result.append(dict(index=row["index"], jpeg_sha=sha, score=float(score),
                           flagged=bool(score > frozen["threshold"]), grade=label["grade"]))
    with (folder / "audit.json").open("x") as out:
        json.dump(result, out, indent=2)
    for grade in "CDU":
        flags = [r["flagged"] for r in result if r["grade"] == grade]
        print(grade, sum(flags), len(flags))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["train", "audit"])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    (train if args.action == "train" else audit)(args.folder)
