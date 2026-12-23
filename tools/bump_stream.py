"""Raw video path for the standalone bump worker. No files are created."""

import hashlib
import os
from pathlib import Path
from contextlib import contextmanager
from contextvars import ContextVar
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from PIL import Image

VERSION = "bump-stream-1.2-rc1"
_neighbors = ContextVar("bump_neighbors", default=None)
_geometry = ThreadPoolExecutor(max_workers=4, thread_name_prefix="bump-geometry")


def standalone(cfg):
    return (
        cfg.get("mode") == "object"
        and cfg.get("labels") == ["减速带"]
        and cfg.get("directory")
        and not cfg.get("project")
        and not cfg.get("target")
        and not cfg.get("per_second")
        and cfg.get("stride", 1) == 1
        and cfg.get("expand")
    )


def enable_installed_router(cfg):
    """Only in the standalone worker. A queued job may predate this release."""
    if not standalone(cfg):
        return
    from perception_pipeline import service_endpoint
    socket = service_endpoint()
    if not socket:
        return  # Offline mode must not silently bind to a legacy service.
    if not Path(socket).is_socket():
        raise RuntimeError("RC3 感知服务不可用")
    if os.getenv("UE5_BUMP_STREAM", "1") != "1" or not os.getenv(
        "UE5_BUMP_ROUTER", str(Path(__file__).with_name("weights") / "bump-router-1.1-rc3.pt")
    ):
        raise RuntimeError("减速带专用路由已禁用，不能降级扫描")
    cfg.update(fusion_preview=True, road_evidence=True)


def bind_router(cfg):
    """Resolve before opening scan history, including fully cached batches."""
    import perception_pipeline as core
    if not standalone(cfg) or not core.service_endpoint():
        return
    if not cfg.get("bump_resize") or not cfg.get("bump_stream"):
        raise ValueError("缺少减速带专用视频处理配置")
    from bump_router import VERSION as router
    core.checked_path("router")
    core.checked_path("backbone")
    cfg.update(bump_router=router, router_sha256=core.manifest()["specialists"]["router"]["sha256"])


def prepare_road(im):
    from perception_schedule import propose_road
    from frame_road_objects import BUMP
    from road_evidence import structure, hump_sign

    result = propose_road(im, {BUMP})
    im._bump_proposal = (result[BUMP], result["ramp"])
    if result[BUMP] >= 7 or result["ramp"]:
        im._bump_structure = structure(im)
        if im._bump_structure["edge"] and result[BUMP] >= 7:
            im._bump_sign = hump_sign(im)
    return result


def resize_batch(crops, size, filt):
    return list(_geometry.map(lambda c: np.asarray(c.resize(size, filt)), crops))


def configure(cfg, matcher=None):
    # Never inherit an experimental setting from a saved job on restart.
    cfg.pop("bump_stream", None)
    cfg.pop("bump_resize", None)
    cfg.pop("bump_router", None)
    cfg.pop("router_sha256", None)
    if (
        os.getenv("UE5_BUMP_STREAM", "1") == "1"
        and cfg.get("mode") == "object"
        and cfg.get("labels") == ["减速带"]
        and cfg.get("directory")
        and not cfg.get("project")
        and not cfg.get("target")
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
        regions = active_windows(im)
        path_weights = os.getenv("UE5_BUMP_ROUTER")
        if path_weights is None:
            installed = Path(__file__).with_name("weights") / "bump-router-1.1-rc3.pt"
            path_weights = str(installed) if installed.is_file() else ""
        if not path_weights and os.getenv("PERCEPTION_SOCKET"):
            raise RuntimeError("减速带专用路由权重不可用")
        if path_weights:
            from bump_router import route
            from modular_bump import multiscale_pattern

            im._road_future = _geometry.submit(prepare_road, im)
            im._pattern_future = _geometry.submit(multiscale_pattern, im)
            regions = route(im, ref, list(regions), path_weights)
        im._bump_windows = [(box, crop.resize((w, h), filt)) for box, crop in regions]
    return im, dict(
        path=ref,
        asset_id=getattr(path, "asset_id", None),
        ext="jpg",
        width=im.width,
        height=im.height,
        sha256=None,
        raw_video=True,
    )


def delivery_jpeg(im):
    # Preserve frame_reader._jpeg's byte identity for review, export and tags.
    bgr = cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR)
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise OSError("视频帧校验失败")
    return buf.tobytes()


def delivery_digest(im):
    return hashlib.sha256(delivery_jpeg(im)).hexdigest()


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
