"""Frozen RO render stress replay. Only run inside the designated read-only CPU sandbox."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import hashlib
from itertools import islice
import json
import math
import os
from pathlib import Path
import re
import sys
import time

import cv2
import numpy as np

from rc11_render_guard import assess_render

WORK = Path("/data/models/tsr_sign_global/runs/rc11_ro_20261229/evaluation/render-stress")
PKG = Path("/data/tsr_p0_runs/ro-p1-890de4a3-20261229")
TOOLS = Path("/opt/ue5_synth/tools")
LIB = Path("/data/tsr_library_v2/RO")
ROOT = Path("/mnt/logs_new/018_LYNK01-001/overseas/Europe/RO/20260916/Vin_device_2M")
SCAN = "a11d4705349e5594b763a8bd8ca782569907f9cf83cb2e3c7124f7c369df626f"
BLIND = "5091b7685622df87f08e2e339be80fa2dd23a1071a0a0ca01095f6314178f864"
SELECTION = "d10deb5c79d4264941b5f603b72cb726324492deafea652a01691ec975e298c4"
GUARD = "5cb77406579787f5310ef0573c6ea063beeff05b74cfffda1dcbcb6b44f54ce9"
CATALOG = "cb361fb7f135614ae59646ce5c369b6ad15a59b9072580ca2b7f4e5743533ac0"
CODE = "65a338e6f0a2e3a2d4380180e1a1c81952ae15a4b3df17cff8e9533a043eb639"
DEPENDENCIES = ("render_selected rc10m_loop rc10m_countries rc10m_infer auto_qc quality_contract "
                "tsr_shape_guard tsr_engine replace_sign tsr_sign_render tsr_sim_v2 pipeline6 asset_fit "
                "scene_optics batch_replace tsr_square_defects sign_realism2 sign_realism "
                "sign_occlusion perception_pipeline ../modules/tsr").split()
PEDESTRIAN = {"square": ("ro_road_sign_g01", "ro_road_sign_g02"), "triangle": ("ro_road_sign_a22",)}
SHAPES = {"square": 1241, "triangle": 113, "circle": 95}
OVER = "blue_white_overexposure"


def require(truth, message):
    if not truth:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def serialize(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def verified(path, pin):
    require(path.resolve(strict=True) == path and path.is_file(), "unexpected input link")
    raw = path.read_bytes()
    require(sha(raw) == pin, "digest mismatch: " + path.name)
    return raw


def save(path, data):
    require(path.parent.resolve(strict=True) == path.parent and WORK in path.parents, "output boundary")
    with path.open("xb") as fh:
        fh.write(data if isinstance(data, bytes) else (serialize(data) + "\n").encode())


def sandbox():
    os.umask(0o077)
    require(Path.cwd() == WORK == WORK.resolve(strict=True), "private directory")
    require(os.environ.get("CUDA_VISIBLE_DEVICES") == "" and not Path("/dev/nvidia0").exists(),
            "must use isolated CPU")
    require(all(os.environ.get(k) == str(WORK / "runtime") for k in ("HOME", "TMPDIR", "XDG_CACHE_HOME")),
            "runtime must stay local")
    mounts = {}
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        fields, fs = line.split(" - ", 1)
        parts = fields.split()
        mounts[parts[4]] = (parts[5].split(",")[0], *fs.split()[:2])
    require(mounts["/"] == ("ro", "ext4", "/dev/nvme0n1p2")
            and mounts[str(WORK)] == ("rw", "ext4", "/dev/nvme0n1p2")
            and mounts["/mnt/logs_new"] == ("ro", "cifs", "//192.168.20.206/logs_new"),
            "unexpected mounts")
    for folder in (ROOT, TOOLS, PKG, LIB):
        require(folder.resolve(strict=True) == folder and os.statvfs(folder).f_flag & os.ST_RDONLY,
                "read-only input required")
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:2])
    cv2.setNumThreads(1)
    require(len(list(Path("/proc/self/task").iterdir())) <= 2, "thread limit")
    verified(Path(__file__).with_name("rc11_render_guard.py").resolve(), GUARD)


def source_key(row):
    path = Path(row["path"])
    require(ROOT in path.parents and ".." not in path.parts, "non-RO or non-2M source")
    rel = path.relative_to(ROOT).parts
    require(len(rel) == 5 and re.fullmatch(r"0916-(?:[1-9]|10)", rel[0])
            and rel[1:3] == ("vin_device_2M", "cam_st_x2f_front"), "unexpected camera")
    match = re.fullmatch(r"\d+_(\d{13})_\d+_\d+\.jpg", path.name)
    require(match, "invalid filename")
    return path.parent, int(match[1])


def nearest(stamps, t, same_set=False):
    pos = bisect_left(stamps, t)
    values = stamps[max(0, pos - 1):pos + 2]
    if same_set:
        values.remove(t)
    return min((abs(v - t) for v in values), default=None)


def separate(rows, blind, selection):
    """Filter identities before inspecting hits. Only metadata is needed from P1."""
    require(not (blind & selection), "blind/P1 overlap")
    grouped, candidates, accepted = defaultdict(list), defaultdict(list), []
    ids, keys = set(), set()
    for row in rows:
        sid = row.get("sha256")
        if sid in blind or row["excluded"]:
            continue
        if sid in selection:
            directory, t = source_key(row)
            grouped[directory].append(t)
            continue
        if row["state"] == "negative":
            require(not row.get("hits"), "unexpected negative detections")
            continue
        if not any(hit["usable"] for hit in row["hits"]):
            continue
        require(row["state"] == "candidate" and re.fullmatch("[0-9a-f]{64}", sid),
                "unexpected candidate")
        directory, t = source_key(row)
        require(sid not in ids and (directory, t) not in keys, "duplicate frame")
        ids.add(sid)
        keys.add((directory, t))
        candidates[directory].append(t)
        accepted.append(row)
    for stamps in list(grouped.values()) + list(candidates.values()):
        stamps.sort()
    result = []
    for row in accepted:
        directory, t = source_key(row)
        delta = nearest(grouped[directory], t)
        require(delta != 0, "same P1 frame under another digest")
        result.append((row, dict(p1_ms=delta, within_ms=nearest(candidates[directory], t, True),
                                 group=sha(str(directory).encode()))))
    return result


def snapshot():
    def pins(name, key, size):
        values = json.loads(verified(PKG / name, key))
        require(len(values) == len(set(values)) == size
                and all(re.fullmatch("[0-9a-f]{64}", s) for s in values), "exclusion list")
        return set(values)

    blind = pins("suppress-samples.json", BLIND, 600)
    p1 = pins("RO-890de4a3-P1/delivery/selection.json", SELECTION, 1060)
    scan = json.loads(verified(PKG / "scan/complete.json", SCAN))
    rows = []
    for name, digest in sorted(scan["parts"].items()):
        require(re.fullmatch(r"part-\d{5}\.json", name), "unexpected shard")
        rows.extend(json.loads(verified(PKG / "scan" / name, digest)))
    require([r["index"] for r in rows] == list(range(24715))
            and (p1 | blind) <= {r.get("sha256") for r in rows}, "snapshot coverage")
    chosen = separate(rows, blind, p1)
    targets = [(r["sha256"], i) for r, _ in chosen for i, h in enumerate(r["hits"]) if h["usable"]]
    require(len(chosen) == 1251 and len(targets) == len(set(targets)) == 1449
            and Counter(h["shape"] for r, _ in chosen for h in r["hits"] if h["usable"]) == SHAPES,
            "unexpected frame/target counts")
    for r, _ in chosen:
        require((r["width"], r["height"]) == (1920, 1080)
                and r["job"] == "890de4a3a0d44535826c9caf53492da4", "unexpected frame")
        for h in r["hits"]:
            x, y, u, v = h["box"]
            require(0 <= x < u <= 1920 and 0 <= y < v <= 1080 and .89 <= h["score"] <= 1
                    and h["source"] == "rc10m-front-v1-4178ea42ca6b-acb72cb22996"
                    and h["tsr_class"] == "traffic sign" and type(h["usable"]) is bool,
                    "unexpected detection")
    order = sorted(targets, key=lambda k: sha(("ro-stress1|" + serialize(k)).encode()))
    return chosen, {key: n for n, key in enumerate(order, 1)}


def restrict(allowed):
    """Keep imported tools off model weights, services, and unselected network frames."""
    def audit(event, args):
        if event == "import" and args[0].split(".")[0] in (
                "torch", "ultralytics", "diffusers", "perception_rpc", "onnxruntime", "cupy"):
            raise RuntimeError("model access forbidden")
        if event in ("socket.connect", "socket.bind", "subprocess.Popen", "os.system"):
            raise RuntimeError("offline replay only")
        if event == "open" and isinstance(args[0], str):
            path = args[0]
            if path.startswith("/mnt/") and path not in allowed:
                raise RuntimeError("frame not selected")
            if path.startswith("/data/avsynth/") or path.endswith((".pt", ".onnx", ".pth")):
                raise RuntimeError("no production state or weights")
    sys.addaudithook(audit)


def backend():
    pins = {name: sha((TOOLS / (name + ".py")).read_bytes()) for name in DEPENDENCIES}
    require(sha(serialize(pins).encode()) == CODE, "rendering code changed")
    require(all(f.resolve(strict=True) == f and f.is_file() for f in LIB.iterdir()), "asset link")
    sys.path.insert(0, str(TOOLS))
    from rc10m_countries import assets
    from rc10m_loop import materials
    from tsr_shape_guard import asset_geometry
    from replace_sign import load_sign
    from batch_replace import std_shape
    from tsr_sign_render import render_sign
    from auto_qc import qc_check
    from tsr_square_defects import detect_defects

    table = assets(str(LIB.parent), "RO")
    require(all(Path(v).parent == LIB for v in table.values()), "non-RO material")
    catalog = [(k, Path(p).name, sha(Path(p).read_bytes()), asset_geometry(p)[0])
               for k, p in sorted(table.items())]
    require(sha(serialize(catalog).encode()) == CATALOG, "RO catalog changed")
    return dict(table=table, options=materials, load=load_sign, shape=std_shape, render=render_sign,
                pixels=qc_check, defects=detect_defects), pins


def jpeg95(image):
    ok, buf = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 95])
    require(ok, "failed encode")
    out = cv2.imdecode(buf, cv2.IMREAD_COLOR)
    require(out is not None and out.shape == image.shape, "failed decode")
    return out, sha(buf)


def object_meta(hit, box):
    return dict(bbox=[round(float(v), 1) for v in box], source_bbox=hit["box"],
                scene_shape=hit["shape"], shape=hit["shape"], orig_class=hit["tsr_class"],
                orig_conf=round(hit["score"], 3))


def patch(image, box):
    x, y, r, b = box
    return image[math.floor(y):math.ceil(b), math.floor(x):math.ceil(r)]


def controls(source, neutral, hits):
    """Neutral JPEG95, uniform +30 BGR, and selective white highlights, without model calls."""
    bright, _ = jpeg95(cv2.add(source, (30, 30, 30, 0)))
    local = source.copy()
    for hit in hits:
        if hit["usable"] and hit["shape"] == "square":
            roi = patch(source, hit["box"])
            _, s, v = cv2.split(cv2.cvtColor(roi, cv2.COLOR_BGR2HSV))
            patch(local, hit["box"])[(s < 50) & (v > 155)] = 252
    local, _ = jpeg95(local)
    result = {}
    for i, hit in enumerate(hits):
        if not hit["usable"]:
            continue
        obj = object_meta(hit, hit["box"])
        base = assess_render(source, neutral, obj)
        row = dict(cue=base["pattern"], neutral=OVER in base["reasons"])
        if hit["shape"] == "square":
            for label, other in (("uniform", bright), ("white", local)):
                test = assess_render(source, other, obj)
                row[label] = OVER in test["reasons"]
                row[label + "_compared"] = bool(test["exposure"]["comparable"])
            row["neutral_compared"] = bool(base["exposure"]["comparable"])
        result[i] = row
    return result


def draw_target(api, original, image, frame, index, restrict_to_crossing):
    hit = frame["hits"][index]
    shape = hit["shape"]
    row = dict(rendered=False, attempts=[])
    # Live rendering always repeats shape inference on the unmodified frame.
    if api["shape"](original, hit["box"]) != shape:
        return image, dict(row, stop="shape_changed")
    table = api["table"]
    if restrict_to_crossing:
        allowed = PEDESTRIAN[shape]
        options = ((name, table[name]) for name in allowed if name in table)
    else:
        options = api["options"](table, shape, "", frame["sha256"])
    neighbors = [h["box"] for j, h in enumerate(frame["hits"]) if j != index]
    for name, path in islice(options, 5):
        seed = int(sha(serialize((frame["sha256"], index, name)).encode())[:8], 16)
        np.random.seed(seed)
        cv2.setRNGSeed(seed & 0x7fffffff)
        candidate, info = api["render"](image, hit["box"], api["load"](path), shape, neighbors=neighbors)
        reason = "ok" if info.get("ok") else info.get("reason") or "render_refused"
        row["attempts"].append([name, reason])
        if info.get("ok"):
            obj = object_meta(hit, info["bbox"])
            obj.update({"class": name}, category=name.split("_")[0], material=Path(path).name,
                       score=obj["orig_conf"], renderer=info["renderer"],
                       projected_points=info.get("projected_points"))
            return candidate, dict(row, rendered=True, obj=obj)
    return image, dict(row, stop=row["attempts"][-1][1] if row["attempts"] else "no_asset")


def pixel_gate(api, source, delivered, obj):
    x, y, r, b = box = obj["bbox"]
    h, w = source.shape[:2]
    if not (0 <= x < r <= w and 0 <= y < b <= h):
        return dict(status="failed", reason="bbox_out_of_bounds")
    if min(r - x, b - y) < 24:
        return dict(status="unchecked", reason="target_too_small")
    passed, record = api["pixels"](source, delivered, np.asarray(box, dtype=float), obj["scene_shape"],
                                  edge_jump_max=38., bright_diff_max=38.)
    return dict(record, status="pixel_clear" if passed else "failed")


def neighbor_delta(hits, rendered, neutral, delivered):
    changed = []
    for j, hit in enumerate(hits):
        if j in rendered:
            continue
        x, y, r, b = hit["box"]
        dx, dy = (r - x) // 6, (b - y) // 6
        core = (x + dx, y + dy, r - dx, b - dy)
        diff = cv2.absdiff(patch(neutral, core), patch(delivered, core))
        if diff.max() >= 24:
            changed.append(j)
    return changed


def save_patch(folder, key, image):
    ok, encoded = cv2.imencode(".png", image)
    require(ok, "crop encoding")
    save(folder / ("%04d.png" % key), encoded.tobytes())


def compose(api, source, neutral, frame, ids, folder, retry):
    image = source.copy()
    objects = {}
    for i, number in ids.items():
        image, row = draw_target(api, source, image, frame, i, i in retry)
        objects[i] = row
    rendered = {i for i, v in objects.items() if v["rendered"]}
    report = dict(targets=objects, frame_status="no_render", neighbor_core=[])
    if not rendered:
        return report
    delivered, report["jpeg_sha256"] = jpeg95(image)
    delivered.flags.writeable = False
    for i in sorted(rendered):
        row = objects[i]
        obj = row["obj"]
        row["pixel"] = pixel_gate(api, source, delivered, obj)
        row["defects"] = api["defects"](source, delivered, obj) if obj["shape"] == "square" else []
        metadata = serialize(obj)
        row["guard"] = assess_render(source, delivered, obj)
        row["jpeg_reference"] = assess_render(neutral, delivered, obj)["reasons"]
        row["neutral_exposure"] = OVER in assess_render(source, neutral, obj)["reasons"]
        require(serialize(obj) == metadata, "guard modified the object")
        save_patch(folder, ids[i], patch(delivered, obj["bbox"]))
    states = {objects[i]["pixel"]["status"] for i in rendered}
    report["frame_status"] = next(s for s in ("failed", "unchecked", "pixel_clear") if s in states)
    report["neighbor_core"] = neighbor_delta(frame["hits"], rendered, neutral, delivered)
    return report


def measure(api, frame, near, labels, out):
    raw = verified(Path(frame["path"]), frame["sha256"])
    require(len(raw) == frame["bytes"], "source length")
    source = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    require(source is not None and source.shape == (1080, 1920, 3), "source decode")
    source.flags.writeable = False
    neutral, _ = jpeg95(source)
    neutral.flags.writeable = False
    hits = frame["hits"]
    ids = {i: labels[(frame["sha256"], i)] for i, h in enumerate(hits) if h["usable"]}
    control = controls(source, neutral, hits)
    retry = {i for i, x in control.items() if x["cue"] is not None and hits[i]["shape"] in PEDESTRIAN}
    meta = {}
    for i, number in ids.items():
        box = hits[i]["box"]
        save_patch(out / "source", number, patch(source, box))
        meta[i] = dict(number=number, box=box, shape=hits[i]["shape"], control=control[i])
    main = compose(api, source, neutral, frame, ids, out / "base", set())
    alt = compose(api, source, neutral, frame, ids, out / "repair", retry) if retry else None
    return dict(sha256=frame["sha256"], near=near, objects=meta, base=main, repair=alt,
                model_checked=False, training_eligible=False)


def run(out):
    started = time.monotonic()
    chosen, labels = snapshot()
    restrict({r["path"] for r, _ in chosen})
    api, pins = backend()
    out.mkdir()
    for name in ("records", "source", "base", "repair"):
        (out / name).mkdir()
    save(out / "inputs.json", dict(scan=SCAN, blind=BLIND, p1=SELECTION, guard=GUARD, code=CODE,
                                    sources=pins, catalog=CATALOG, script=sha(Path(__file__).read_bytes()),
                                    opencv=cv2.__version__, numpy=np.__version__, python=sys.version.split()[0]))
    completed = {}
    for n, (frame, near) in enumerate(chosen, 1):
        record = measure(api, frame, near, labels, out)
        filename = "%04d.json" % n
        blob = (serialize(record) + "\n").encode()
        save(out / "records" / filename, blob)
        completed[filename] = sha(blob)
        if n == 1 or n % 50 == 0 or n == len(chosen):
            print(serialize(dict(frames=n, total=len(chosen), sec=round(time.monotonic() - started, 1))),
                  flush=True)
    require(len(list(Path("/proc/self/task").iterdir())) <= 2, "unexpected worker threads")
    save(out / "complete.json", dict(records=completed, seconds=round(time.monotonic() - started, 1),
                                     inputs=sha((out / "inputs.json").read_bytes())))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    args = parser.parse_args()
    require(re.fullmatch("[a-z][a-z0-9-]{0,35}", args.name), "invalid run name")
    sandbox()
    run(WORK / args.name)
