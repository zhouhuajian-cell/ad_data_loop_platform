"""Local-only perception client. No paths to source frames or pickled objects cross the socket."""

import os
import json
import socket
import struct
import numpy as np

if __package__:
    from . import perception_pipeline as core
else:
    import perception_pipeline as core

VERSION = core.PROTOCOL
MAX_BYTES = 96 << 20
MAX_BATCH = 8
WEIGHTS = core.DETECTORS


def validate_boxes(names, boxes, images):
    if not names or len(boxes)!=len(images):
        raise ValueError("missing detection results")
    for b, im in zip(boxes,images):
        h,w = im.shape[:2]
        if (b.ndim != 2 or b.shape[1]!=6 or not np.isfinite(b).all()
                or (b[:, :2] < 0).any() or (b[:, 2:4] > [w,h]).any()
                or (b[:, 2:4] <= b[:, :2]).any()
                or (b[:, 4:] < 0).any() or (b[:,4]>1).any()
                or (b[:,5]>=len(names)).any() or (b[:,5]%1!=0).any()):
            raise ValueError("invalid detection result")


def endpoint():
    return core.service_endpoint()


def send(sock, info, arrays=()):
    parts = [np.ascontiguousarray(a) for a in arrays]
    if sum(a.nbytes for a in parts) > MAX_BYTES:
        raise ValueError("payload too large")
    header = json.dumps(
        dict(info, version=VERSION, parts=[(a.dtype.str, a.shape) for a in parts]),
        allow_nan=False,
        ensure_ascii=False,
    ).encode()
    if len(header) > 1048576:
        raise ValueError("header too large")
    sock.sendall(struct.pack("!I", len(header)) + header)
    for part in parts:
        if part.nbytes:
            sock.sendall(memoryview(part).cast("B"))


def read(sock, n):
    buf = bytearray(n)
    view = memoryview(buf)
    while view:
        size = sock.recv_into(view)
        if not size:
            raise ConnectionError("truncated perception response")
        view = view[size:]
    return buf


def receive(sock):
    import math

    n = struct.unpack("!I", read(sock, 4))[0]
    if not 0 < n <= 1048576:
        raise ValueError("invalid header size")
    info = json.loads(read(sock, n))
    parts = info.pop("parts")
    if info.pop("version") != VERSION or len(parts) > MAX_BATCH:
        raise ValueError("protocol mismatch")
    arrays = []
    remaining = MAX_BYTES
    for dt, shape in parts:
        if (
            dt not in ("|u1", "<i8", "<f4", "<f2", "<i4")
            or not 1 <= len(shape) <= 4
            or not all(type(k) == int and 0 <= k <= 100000 for k in shape)
        ):
            raise ValueError("unsupported tensor")
        size = math.prod(shape) * np.dtype(dt).itemsize
        if size > remaining:
            raise ValueError("payload too large")
        remaining -= size
        arrays.append(np.frombuffer(read(sock, size), dtype=dt).reshape(shape))
    return info, arrays


def call(op, arrays=(), **params):
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(120)
        sock.connect(endpoint())
        send(
            sock, dict(op=op, build=core.release_id(), params=params, priority=int(os.getenv("PERCEPTION_PRIORITY", "1"))), arrays
        )
        info, parts = receive(sock)
    if "error" in info:
        raise RuntimeError("GPU service: " + info["error"])
    core.check_release(info.get("perception_release", {}))
    return info, parts


class RemoteYOLO:
    def __init__(self, weight, prompts=None):
        self.weight = str(weight)
        if self.weight not in WEIGHTS:
            raise ValueError("unregistered perception weights")
        self.prompts = list(prompts or ())
        self._names = dict(enumerate(self.prompts))

    def to(self, *args, **kwargs):
        return self

    @property
    def names(self):
        if not self._names:
            self._names = dict(
                enumerate(call("names", weight=self.weight, prompts=self.prompts)[0]["names"])
            )
        return self._names

    def predict(self, source, **kwargs):
        import torch
        from ultralytics.engine.results import Results

        images = source if isinstance(source, (tuple, list)) else [source]
        for k in ("device", "batch", "verbose"):
            kwargs.pop(k, None)
        results = []
        for start in range(0, len(images), MAX_BATCH):
            batch = images[start : start + MAX_BATCH]

            def pixels(im):
                if isinstance(im, (str, os.PathLike)):
                    import cv2

                    value = cv2.imread(os.fspath(im))
                    if value is None:
                        raise ValueError("unreadable detector input")
                    return value
                return im if isinstance(im, np.ndarray) else np.asarray(im.convert("RGB"))[:, :, ::-1]

            arrays = [pixels(im) for im in batch]
            if sum(im.nbytes for im in arrays) > MAX_BYTES:
                if len(batch) == 1:
                    raise ValueError("frame too large")
                for im in arrays:
                    results.extend(self.predict(im, **kwargs))
                continue
            info, boxes = call(
                "detect", arrays, weight=self.weight, prompts=self.prompts, options=kwargs
            )
            validate_boxes(info["names"], boxes, arrays)
            self._names = dict(enumerate(info["names"]))
            for im,b in zip(arrays,boxes):
                result = Results(orig_img=im,path="",names=self._names,boxes=torch.from_numpy(b))
                result.perception_release = info["perception_release"]
                results.append(result)
        return results

    __call__ = predict


def detector(weight, prompts=None):
    if endpoint():
        return RemoteYOLO(weight, prompts)
    from ultralytics import YOLO

    model = YOLO(weight)
    if prompts is not None:
        model.set_classes(prompts)
    return model


class RemotePose:
    remote_pose = True

    def english(self,text):
        from frame_condition import NAMES
        if text in NAMES or text.isascii():
            return NAMES.get(text,text)
        return call("translate",text=text)[0]["value"]

    def score(self,image,description):
        return call("score",[np.asarray(image.convert("RGB"))],text=description)[0]["value"]

    def verify(self,crop,prompt):
        return call("verify",[np.asarray(crop.convert("RGB"))],text=prompt)[0]["value"]


class RemoteEncoder:
    def __init__(self, name=core.SIGLIP):
        self.name = name

    def _encode(self, op, **kwargs):
        import torch

        arrays = [value.detach().cpu().numpy() for value in kwargs.values()]
        outputs = []
        for i in range(0, len(arrays[0]), 32):
            _, result = call(op, [x[i : i + 32] for x in arrays], keys=list(kwargs), name=self.name)
            outputs.append(torch.from_numpy(result[0]))
        return torch.cat(outputs).to(next(iter(kwargs.values())).device)

    def get_image_features(self, **kw):
        return self._encode("image", **kw)

    def get_text_features(self, **kw):
        return self._encode("text", **kw)


def describe(images):
    if not endpoint():
        if __package__:
            from .perception_visual import shared
        else:
            from perception_visual import shared
        return shared(os.getenv("PERCEPTION_DEVICE", "cuda")).describe(images)
    return np.concatenate(
        [
            call("describe", [np.asarray(im) for im in images[i : i + MAX_BATCH]])[1][0]
            for i in range(0, len(images), MAX_BATCH)
        ]
    )


class RemoteMask:
    """Keep model-specific post-processing and camera resolution at the consumer."""

    def __init__(self, name, half):
        from transformers import AutoConfig

        self.config = AutoConfig.from_pretrained(name, local_files_only=True)
        self.name = str(name)
        self.half = half

    def eval(self):
        return self

    def __call__(self, **inputs):
        import torch
        from types import SimpleNamespace

        device = inputs["pixel_values"].device
        values = [v.detach().cpu().numpy() for v in inputs.values()]
        _, outputs = call("mask_logits", values, keys=list(inputs), name=self.name, half=self.half)
        cls, mask = [torch.from_numpy(arr).to(device) for arr in outputs]
        return SimpleNamespace(class_queries_logits=cls, masks_queries_logits=mask)


def mask_model(name, device, dtype=None):
    import torch

    if endpoint():
        return RemoteMask(name, dtype == torch.float16)
    from transformers import Mask2FormerForUniversalSegmentation

    return (
        Mask2FormerForUniversalSegmentation.from_pretrained(name, local_files_only=True)
        .to(device=device, dtype=dtype or torch.float32)
        .eval()
    )
