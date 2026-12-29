"""Optional QC3 evidence. Only the isolated child imports inference libraries."""
import hashlib
import json
import math
import os
from pathlib import Path
import queue
import signal
import subprocess
import sys
import tempfile
import threading
from contextlib import suppress

PYTHON = "/opt/ad_mining/venv/bin/python"
WEIGHT = Path("/opt/ue5_releases/qc3-dual-20261229-01/qc3.pt")
SHA = "5361405b54d2d0026fc24a72c344a93d120d1f0aeab819ac5c65f25103099bc9"
NAMES = "speed_limit prohibition warning mandatory guide signal crosswalk".split()


def _empty(unavailable=True):
    return dict(matched=False, unavailable=unavailable, confidence=None,
                iou=None, class_id=None, mode=None)


def _environment(tmp):
    env = dict(PATH="/usr/bin:/bin", CUDA_VISIBLE_DEVICES="-1", HIP_VISIBLE_DEVICES="-1",
               YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false", HF_HUB_OFFLINE="1",
               OPENCV_OPENCL_RUNTIME="disabled", CUDA_CACHE_DISABLE="1")
    for key in ("HOME TMPDIR YOLO_CONFIG_DIR MPLCONFIGDIR XDG_CACHE_HOME "
                "XDG_CONFIG_HOME HF_HOME TORCH_HOME TRITON_CACHE_DIR TORCHINDUCTOR_CACHE_DIR").split():
        env[key] = tmp
    for key in "OMP OPENBLAS MKL NUMEXPR BLIS".split():
        env[key + "_NUM_THREADS"] = "2"
    return env


def _read(stream, replies):
    try:
        for line in iter(lambda: stream.readline(1024), b""):
            replies.put(line)
    finally:
        replies.put(None)
        stream.close()


class Client:
    """Sequential requests. A failed worker stays disabled for this task."""
    def __init__(self):
        self._proc = self._tmp = None
        self._closed = False
        self._replies = queue.Queue()

    def _start(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="qc3-", dir="/tmp")
        tmp = self._tmp.name
        self._proc = subprocess.Popen(
            [PYTHON, "-I", "-B", str(Path(__file__).resolve())],
            cwd=tmp, env=_environment(tmp), start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        threading.Thread(target=_read, args=(self._proc.stdout, self._replies),
                         daemon=True).start()
        os.set_blocking(self._proc.stdin.fileno(), False)

    def check(self, jpeg, digest, bbox):
        if self._closed:
            return _empty()
        try:
            request = json.dumps([os.path.abspath(jpeg), digest, list(bbox)],
                                 allow_nan=False).encode() + b"\n"
            if len(request) > 4096:
                return _empty()
        except Exception:
            return _empty()
        try:
            first = self._proc is None
            if first:
                self._start()
            if os.write(self._proc.stdin.fileno(), request) != len(request):
                raise IOError("short write")
            result = json.loads(self._replies.get(timeout=90 if first else 30))
            if type(result["matched"]) is not bool or type(result["unavailable"]) is not bool:
                raise ValueError("bad response")
            return result
        except Exception:
            self.close()
            return _empty()

    def close(self):
        self._closed = True
        proc, self._proc = self._proc, None
        if proc is not None:
            with suppress(Exception):
                proc.stdin.close()
            with suppress(Exception):
                os.killpg(proc.pid, signal.SIGKILL)
            with suppress(Exception):
                proc.kill()
            with suppress(Exception):
                proc.wait(timeout=1)

        if self._tmp is not None:
            with suppress(Exception):
                self._tmp.cleanup()
            self._tmp = None


def _isolate():
    # Linux filter inherited by native libraries and their subprocesses.
    import ctypes as c
    import errno
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:2])
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    ctx = c.c_void_p(lib.seccomp_init(0x7fff0000))  # SCMP_ACT_ALLOW
    if not ctx:
        raise RuntimeError("seccomp initialization failed")
    try:
        for name in (b"socket", b"connect"):
            nr = lib.seccomp_syscall_resolve_name(name)
            if nr < 0 or lib.seccomp_rule_add(ctx, 0x50000 | errno.EPERM, nr, 0):
                raise RuntimeError("network filter failed")
        if lib.seccomp_load(ctx):
            raise RuntimeError("network filter failed")
    finally:
        lib.seccomp_release(ctx)


def _verified(path, digest):
    data = Path(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("SHA mismatch")
    return data


def _load():
    local = Path("qc3.pt")
    local.write_bytes(_verified(WEIGHT, SHA))
    import cv2
    import torch
    from ultralytics import YOLO
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    net = YOLO(str(local.resolve()))
    if net.task != "detect" or net.names != dict(enumerate(NAMES)):
        raise ValueError("unexpected detector")
    return net


def _box(values):
    x, y, r, b = values
    if not (x < r and y < b and all(map(math.isfinite, values))):
        raise ValueError("invalid box")
    return x, y, r, b


def _predict(net, image, box=None):
    import cv2
    left = top = 0
    sx = sy = 1
    if box is not None:
        x, y, r, b = box
        pad = int(max(r - x, b - y) * .35)
        left, top = max(0, math.floor(x) - pad), max(0, math.floor(y) - pad)
        image = image[top:math.ceil(b) + pad, left:math.ceil(r) + pad]
        h, w = image.shape[:2]
        scale = max(1., 320 / max(w, h))
        rw, rh = round(w * scale), round(h * scale)
        image = cv2.resize(image, (rw, rh), interpolation=cv2.INTER_CUBIC)
        sx, sy = rw / w, rh / h
    # Ultralytics uses strict > for conf. Apply inclusive .75 below.
    res = net.predict(image, device="cpu", imgsz=960 if box else 1280,
                      conf=.749999, iou=.7, verbose=False, save=False, show=False)[0]
    hits = []
    for x, y, r, b, score, cid in res.boxes.data.cpu().tolist():
        if not (0 <= score <= 1 and cid in range(7)):
            raise ValueError("invalid prediction")
        coords = _box((x / sx + left, y / sy + top, r / sx + left, b / sy + top))
        if score >= .75:
            hits.append((coords, score, int(cid)))
    return hits


def _match(box, hits, mode):
    x, y, r, b = box
    best = _empty(False)
    for (l, t, u, v), score, cid in hits:
        inter = max(0, min(r, u) - max(x, l)) * max(0, min(b, v) - max(y, t))
        iou = inter / ((r - x) * (b - y) + (u - l) * (v - t) - inter)
        if iou >= .5 and score > (best["confidence"] or 0):
            best.update(matched=True, confidence=score, iou=iou, class_id=cid, mode=mode)
    return best


class _Detector:
    def __init__(self, net):
        self.net = net
        self.digest = self.full = None

    def check(self, jpeg, digest, bbox):
        import cv2
        import numpy as np
        data = _verified(jpeg, digest)
        if digest != self.digest:
            image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            if image is None:
                raise ValueError("decode failed")
            self.image, self.digest, self.full = image, digest, None
        box = _box(bbox)
        h, w = self.image.shape[:2]
        if not (0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h):
            raise ValueError("outside frame")
        result = _match(box, _predict(self.net, self.image, box), "crop")
        if result["matched"]:
            return result
        if self.full is None:
            self.full = _predict(self.net, self.image)
        return _match(box, self.full, "full")


def _serve():
    # Reserve the original pipe for replies before even native imports can log.
    with os.fdopen(os.dup(1), "w") as replies:
        os.dup2(2, 1)
        _isolate()
        detector = _Detector(_load())
        for line in sys.stdin.buffer:
            try:
                result = detector.check(*json.loads(line))
            except Exception:
                result = _empty()
            print(json.dumps(result, allow_nan=False), file=replies, flush=True)


if __name__ == "__main__":
    _serve()
