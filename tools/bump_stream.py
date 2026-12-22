"""Raw video path for the standalone bump worker. No files are created."""

import hashlib
import os
from contextlib import contextmanager
from contextvars import ContextVar

import cv2
import numpy as np
from PIL import Image

VERSION = "bump-stream-1.0.0"
_neighbors = ContextVar("bump_neighbors", default=None)


def configure(cfg, matcher=None):
    # Never inherit an experimental setting from a saved job on restart.
    cfg.pop("bump_stream", None)
    cfg.pop("bump_resize", None)
    if (
        os.getenv("UE5_BUMP_STREAM", "1") == "1"
        and cfg.get("mode") == "object"
        and cfg.get("labels") == ["减速带"]
        and cfg.get("directory")
        and not cfg.get("project")
        and not cfg.get("target")
        and not cfg.get("reuse_tags", True)
        and not cfg.get("per_second")
        and cfg.get("stride", 1) == 1
        and cfg.get("fusion_preview")
        and cfg.get("road_evidence")
        and cfg.get("inference_service")
    ):
        cfg["bump_stream"] = VERSION
        proc = getattr(getattr(matcher, "proc", None), "image_processor", None)
        if proc and proc.do_resize and "width" in proc.size and "height" in proc.size:
            cfg["bump_resize"] = [
                proc.size["width"],
                proc.size["height"],
                int(proc.resample),
            ]


def raw_rgb(ref):
    import source_frames

    reader = source_frames.reader()
    src, stamp, index = reader._video_parts(str(ref))
    frame = reader._decode(src, stamp, index)
    if frame.shape[0] * frame.shape[1] > 45000000:
        raise ValueError("视频分辨率超出限制")
    return Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))


def read(path, fallback, resize=None):
    import source_frames

    ref = str(path)
    if not source_frames.is_reference(ref):
        return fallback(path)
    reader = source_frames.reader()
    if (
        not reader.is_video(ref)
        or reader.is_vin(reader.source_path(ref))
        or not hasattr(reader, "_decode")
        or not hasattr(reader, "_video_parts")
    ):
        return fallback(path)
    try:
        im = raw_rgb(ref)
    except (cv2.error, ValueError, OSError, RuntimeError):
        return None
    if resize and min(im.size) >= 64:
        from modular_bump import active_windows

        w, h, filt = resize
        im._bump_windows = [
            (box, crop.resize((w, h), filt)) for box, crop in active_windows(im)
        ]
    return im, dict(
        path=ref,
        asset_id=getattr(path, "asset_id", None),
        ext="jpg",
        width=im.width,
        height=im.height,
        sha256=None,
        raw_video=True,
    )


def delivery_digest(im):
    # Preserve frame_reader._jpeg's byte identity for review, export and tags.
    bgr = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise OSError("视频帧校验失败")
    return hashlib.sha256(buf).hexdigest()


@contextmanager
def current_batch(items):
    token = _neighbors.set(
        {meta["path"]: im for im, meta in items if meta.get("raw_video")}
    )
    try:
        yield
    finally:
        _neighbors.reset(token)


def adjacent(path, ref, fallback):
    frames = _neighbors.get()
    if not frames or path not in frames:
        return fallback(ref)[1]
    if ref in frames:
        return frames[ref]
    try:
        return raw_rgb(ref)
    except cv2.error as exc:
        raise OSError(str(exc)) from exc


def unique_regions(crops):
    """Deduplicate exact model inputs only. Retain all original output positions."""
    keys, unique, order = {}, [], []
    for im in crops:
        key = im.mode, im.size, im.tobytes()
        if key not in keys:
            keys[key] = len(unique)
            unique.append(im)
        order.append(keys[key])
    return unique, order
