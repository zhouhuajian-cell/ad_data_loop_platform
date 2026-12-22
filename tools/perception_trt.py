"""Private, parity-tested static TensorRT plan for vehicle context verification."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from perception_pipeline import OBJECT_MODEL

OPTIONS = dict(imgsz=960, conf=.2, classes=[2, 3, 5, 7])
SHAPE = [544, 960]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_plan(root):
    import tensorrt
    import torch

    path = root / "yolov8x.engine"
    meta = json.loads((root / "parity.json").read_text())
    expected = dict(device=torch.cuda.get_device_name(0), trt=tensorrt.__version__,
                    source=digest(OBJECT_MODEL), engine=digest(path),
                    shape=SHAPE, options=OPTIONS, batch=1, approved=True)
    if any(meta.get(k) != v for k, v in expected.items()):
        raise ValueError("TensorRT plan or parity contract changed")
    from ultralytics import YOLO
    return YOLO(str(path), task="detect")


def predict_plan(model, arrays):
    results = model.predict(arrays, device=0, verbose=False, batch=1, rect=False,
                            **dict(OPTIONS, imgsz=SHAPE))
    if len(results) != 1:
        raise ValueError("incomplete TensorRT batch")
    boxes = results[0].boxes.data.float().cpu().numpy()
    if (boxes.ndim != 2 or boxes.shape[1] != 6 or not np.isfinite(boxes).all()
            or not np.isin(boxes[:, 5], OPTIONS["classes"]).all()
            or np.any(boxes[:, :2] >= boxes[:, 2:4])
            or np.any((boxes[:, 4] < OPTIONS["conf"]) | (boxes[:, 4] > 1))):
        raise ValueError("invalid TensorRT output")
    return dict(names=[model.names[k] for k in range(len(model.names))]), [boxes]


def predict_if_ready(engine, weight, arrays, opts):
    directory = os.getenv("PERCEPTION_TRT_DIR")
    if (not directory or weight != OBJECT_MODEL or opts != OPTIONS or len(arrays) != 1
            or engine.counts["trt_disabled"]):
        return None
    h, w = arrays[0].shape[:2]
    # Match PyTorch's stride-32 rectangular letterbox exactly.
    if not h or h * 16 != w * 9:
        return None
    key = ("trt", directory)
    try:
        model = engine.load(key, lambda: load_plan(Path(directory)))
        output = predict_plan(model, arrays)
        engine.counts["trt_frames"] += 1
        return output
    except Exception as exc:
        engine.cache.pop(key, None)
        engine.counts["trt_disabled"] += 1
        engine.counts["trt_error_" + type(exc).__name__] += 1
        return None
