"""Shared speed-bump inference. Candidates are not confirmed object labels."""
from functools import lru_cache

from bump_region import VERSION, fuse
from frame_road_objects import BUMP


def verify(matcher, images, metadata, rows):
    """Review scheduled proposals without changing unrelated categories."""
    import bump_stream
    import road_evidence

    if not len(images) == len(metadata) == len(rows):
        raise ValueError("bump batch alignment")
    proposed = [any(h["label"] == BUMP for h in row) for row in rows]
    with bump_stream.current_batch(zip(images, metadata)):
        road_evidence.verify(matcher, images, metadata, rows)
        if BUMP in matcher.cfg["labels"] and matcher.cfg.get("expand"):
            bumps = [[h for h in row if h["label"] == BUMP] for row in rows]
            fuse(matcher, images, bumps, proposed)
            from bump_classifier import filter_hits
            filter_hits(matcher, images, bumps)
            for row, hits in zip(rows, bumps):
                row[:] = [h for h in row if h["label"] != BUMP] + hits
    from road_feedback import refine
    refine(matcher, images, metadata, rows)


@lru_cache(maxsize=1)
def _encoder():
    from bump_stream import VERSION as stream
    from perception_objects import ObjectEncoder
    from frame_fusion import build

    # The bump-only schedule never calls the general object detector.
    matcher = ObjectEncoder(dict(mode="object", labels=[BUMP], expand=True,
                                 confidence=.35, bump_stream=stream, bump_fusion=VERSION))
    matcher.prepare_labels()
    matcher.fusion = build(matcher)
    return matcher


def detect(images, metadata, matcher=None, ranked=None):
    """Return one list per RGB frame, with xyxy pixel coordinates."""
    if len(images) != len(metadata):
        raise ValueError("bump batch alignment")
    if not images:
        return []
    m = matcher or _encoder()
    rows = m.fusion.schedule(images, ranked if ranked is not None else [False]*len(images))
    verify(m, images, metadata, rows)
    return rows


def _source(frame):
    """Use original pixels and verify the Clip digest before attaching evidence."""
    import hashlib
    import cv2
    import numpy as np
    from PIL import Image
    import bump_stream
    import source_frames
    from clip_evidence import Detector, frame_version

    path = frame["path"]
    version = frame_version(path)
    if version != frame["source_version"]:
        raise ValueError("speed bump source version changed")
    if source_frames.is_reference(path):
        # Clip hashes its resized BGR representation for virtual sources.
        def fallback(ref):
            bgr = source_frames.bgr(ref)
            return Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)), dict(path=ref)
        item = bump_stream.read(path, fallback, (384, 384, Image.BICUBIC))
        if item is None:
            raise ValueError("unreadable bump source")
        im, meta = item
        # frame_reader.bgr decodes a quality-95 JPEG for video references.
        # Reconstruct that representation solely for the existing Clip digest.
        view = im
        if meta.get("raw_video"):
            import io
            with Image.open(io.BytesIO(bump_stream.delivery_jpeg(im))) as jpeg:
                view = jpeg.convert("RGB")
        raw = Detector.prepare(cv2.cvtColor(np.asarray(view), cv2.COLOR_RGB2BGR)).tobytes()
    else:
        raw = source_frames.read_bytes(path)
        bgr = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        if bgr is None:
            raise ValueError("unreadable bump source")
        im, meta = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)), dict(path=path)
    if frame_version(path) != version or hashlib.sha256(raw).hexdigest() != frame["source_sha256"]:
        raise ValueError("speed bump source content changed")
    return im, meta


def attach(frames):
    """Clip and production use normalized candidate regions, never auto-confirm."""
    import perception_pipeline as core
    build = core.release_id()
    pending = [f for f in frames if f.get("readable") and
               (f.get("speed_bumps") or {}).get("build") != build]
    for start in range(0, len(pending), 6):
        batch = pending[start:start+6]
        images, metadata = zip(*(_source(f) for f in batch))
        rows = detect(images, metadata)
        if len(rows) != len(batch):
            raise ValueError("missing speed bump results")
        for frame, im, hits in zip(batch, images, rows):
            candidates = []
            for hit in hits:
                x, y, u, v = hit["box"]
                box = [x/im.width, y/im.height, u/im.width, v/im.height]
                if not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1):
                    raise ValueError("invalid speed bump region")
                candidates.append(dict(label=BUMP, box_norm=box, similarity=hit["score"],
                                       scale=hit.get("scale"), structure=hit.get("structure")))
            frame["speed_bumps"] = dict(version=VERSION, build=build, candidates=candidates)
