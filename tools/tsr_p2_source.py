"""Read the sealed RO P1 batch, using only its verified, non-reserved source images."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

if __package__:
    from . import tsr_p0_package as package
    from .tsr_p1_truth_search import JOB, read
else:
    import tsr_p0_package as package
    from tsr_p1_truth_search import JOB, read

PIN = "82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70"
P1 = Path("/data/tsr_p0_runs/ro-p1-890de4a3-20261229")
RUN = P1 / "RO-890de4a3-P1"
DELIVERY = RUN / "delivery"
PACK = DELIVERY / "packages" / PIN
TASKS = DELIVERY / "truth/tasks"
RESERVED = "5091b7685622df87f08e2e339be80fa2dd23a1071a0a0ca01095f6314178f864"
SOURCE_PIN = "015161d0839dcf54a39dc5938f2d68278412c6b7fe24f4b3c17b7e19378b0142"
TASK_PIN = "3198933b2f551c705490f49518ed3f7223746a139bf35fd6aacac751915da589"
GUARD = Path("/data/models/tsr_sign_global/runs/v4-rc3-20261226/tsr_training_guard.py")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def checked(path, pin):
    require(not path.is_symlink() and path.is_file(), "missing or linked evidence: " + path.name)
    raw = path.read_bytes()
    require(digest(raw) == pin, "changed evidence: " + path.name)
    return raw


def put(path, data):
    """Write a new canonical artifact. Refuse to replace a different run."""
    blob = package._json(data)
    if path.exists():
        require(checked(path, digest(blob)) == blob, "existing result differs")
        return
    tmp = path.with_name("." + path.name + "." + str(os.getpid()))
    with tmp.open("xb") as stream:
        stream.write(blob)
        stream.flush()
        os.fsync(stream.fileno())
    os.link(tmp, path)
    tmp.unlink()


def environment(root):
    root = Path(root).absolute()
    require(root.parent == P1.parent and re.fullmatch("ro-p2-890de4a3-[a-zA-Z0-9-]+", root.name)
            and root == root.resolve(), "choose an independent RO P2 workspace")
    os.umask(0o077)
    root.mkdir(parents=False, exist_ok=True)
    runtime = root / "runtime"
    require(not runtime.is_symlink(), "linked runtime")
    runtime.mkdir(exist_ok=True)
    for key in "HOME XDG_CACHE_HOME YOLO_CONFIG_DIR MPLCONFIGDIR".split():
        os.environ[key] = str(runtime)
    for key in ("OMP", "OPENBLAS", "MKL", "NUMEXPR"):
        os.environ[key + "_NUM_THREADS"] = "1"
    os.environ.update(YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false", HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false",
                      CUDA_CACHE_DISABLE="1", OPENCV_OPENCL_RUNTIME="disabled")
    os.chdir(root)
    return root


def lease():
    checked(GUARD, "581218525ad273c4176ee929464b9723e45321d947c4fdc4ec4472b662b5eb62")
    sys.path.insert(0, str(GUARD.parent))
    from tsr_training_guard import training_lease
    import torch
    require(torch.cuda.is_available(), "GPU unavailable")
    return training_lease()


def records(directory, *, full=True):
    """Verify the selected immutable release before consulting any prediction."""
    root = Path(directory)
    require(root.name == PIN and not root.is_symlink(), "unexpected RO cohort")
    manifest = json.loads(checked(root / "manifest.json", PIN))
    require(manifest["country"] == "RO" and manifest["mode"] == "prelabel"
            and manifest["training_eligible"] is False and manifest["labels_complete"] is False
            and manifest["frame_count"] == manifest["object_count"] == 1060, "P1 scope")
    if full:
        require(package.readback(root) == manifest, "readback mismatch")
    data, tracks = {}, set()
    for entry in manifest["frames"]:
        fid = entry["frame_id"]
        ann = package._load(checked(root / (fid + ".json"), entry["json_sha256"]))
        rec = ann["record"]
        obj, = rec["objects"]
        frame = rec["frame"]
        track = rec["track_evidence"][obj["target_id"]]["track_id"]
        require(fid == frame["frame_id"] == frame["sha256"] and fid not in data and track not in tracks
                and frame["source_job"] == JOB and frame["country"] == "RO"
                and rec["image_sha256"] == entry["image_sha256"] and ann["truth"] is None
                and obj["semantic_verified"] is False, "frame or track identity")
        tracks.add(track)
        data[fid] = rec
    return data


def sources(data):
    blocked = json.loads(checked(P1 / "suppress-samples.json", RESERVED))
    table = json.loads(checked(P1 / "source-bindings.json", SOURCE_PIN))
    rows = json.loads(checked(TASKS / "frames.json", TASK_PIN))
    require(len(set(blocked)) == len(blocked) == 600 and set(blocked).isdisjoint(table)
            and len(rows) == len(data) and {r["frame_id"] for r in rows} == data.keys(),
            "reserved or missing source")
    for row in rows:
        fid = row["frame_id"]
        frame = data[fid]["frame"]
        extracted = {key: frame[key] for key in ("frame_id", "source_job", "timestamp_ms",
                                                  "width", "height", "camera")}
        extracted["path_sha256"] = digest(frame["path"].encode())
        require(row == extracted and table[fid] == dict(row, path=frame["path"]),
                "source binding mismatch")
    return {fid: table[fid] for fid in data}


def original(frame):
    import cv2
    import numpy as np
    fid = package._digest(frame["frame_id"])
    raw = checked(TASKS / (fid + ".image"), fid)
    image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    require(image is not None and image.shape[:2] == (frame["height"], frame["width"]), "source decode")
    return image
