"""Decode actual video frames into immutable, source-linked Clip records."""
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import cv2
from PIL import Image

import clip_flow
import source_frames

VIDEO_EXTS = {".avi", ".mp4", ".mkv", ".mov", ".vin"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png"}


def revision(path):
    st = path.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


def records(path, version, frames, times, fps, indices, basis):
    for start in range(0, len(frames), 20):
        stop = min(start + 20, len(frames))
        yield dict(clip_id=f"{path.stem}-{start:08d}", video_id=str(path),
                   source_revision=version, fps=fps,
                   start_timestamp=times[start], end_timestamp=times[stop - 1],
                   frame_paths=frames[start:stop], frame_timestamps=times[start:stop],
                   source_frame_indices=indices[start:stop], timestamp_basis=basis)


def decode_video(path, step=1):
    """Index source frame positions; image bytes are decoded when consumed."""
    path=Path(os.path.abspath(str(path)))
    version=revision(path)
    ref=source_frames.reader()
    stamp=ref.version(str(path))
    key=hashlib.sha256((str(path)+'|'+version).encode()).hexdigest()[:16]
    cap=ref.capture(str(path))
    try:
        fps=float(cap.get(cv2.CAP_PROP_FPS))
        count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if not cap.isOpened() or not math.isfinite(fps) or not 0<fps<1000 or count<1:
            raise ValueError(f"无法读取视频帧数或 FPS {path}")
        if ref.is_vin(str(path)):
            from vin_reader import index as vin_index
            native=vin_index(str(path),stamp)
            first=native[0].ns
            indices=[]
            times=[]
            last=-1.0
            for i,frame in enumerate(native):
                timestamp=(frame.ns-first)/1e9
                if timestamp>=last+.5-1e-7:
                    indices.append(i)
                    times.append(timestamp)
                    last=timestamp
            basis='vin_timestamp_relative'
        else:
            stride=max(1,math.ceil((.5-1e-7)*fps))*max(1,int(step or 1))
            indices=list(range(0,count,stride))
            times=[i/fps for i in indices]
            basis='frame_index/fps'
        if not indices or revision(path)!=version or ref.version(str(path))!=stamp:
            raise ValueError(f"视频为空或索引期间发生变化 {path}")
        frames=[ref.video_ref(str(path),stamp,i,f'{key}_{i:010d}.jpg') for i in indices]
        return list(records(path,version,frames,times,fps,indices,basis))
    finally:
        cap.release()


def decode_event_windows(path, sample_every=10, window_seconds=15.0, stride_seconds=7.5):
    """Event windows: sample every Nth native frame, cut overlapping time windows.

    For 30fps input, sample_every=10 gives 3fps; a 15s window has ~45 frames and
    a 7.5s stride gives 50% overlap. VIN timestamps come from the container's
    native frame timestamps (do not assume CFR).
    """
    sample_every = max(1, int(sample_every))
    window_seconds = float(window_seconds)
    stride_seconds = float(stride_seconds)
    if window_seconds <= 0 or stride_seconds <= 0:
        raise ValueError("事件窗口秒数和步长必须大于 0")
    path = Path(os.path.abspath(str(path)))
    version = revision(path)
    ref = source_frames.reader()
    stamp = ref.version(str(path))
    key = hashlib.sha256((str(path) + '|' + version).encode()).hexdigest()[:16]
    cap = ref.capture(str(path))
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if not cap.isOpened() or not math.isfinite(fps) or not 0 < fps < 1000 or count < 1:
            raise ValueError(f"无法读取视频帧数或 FPS {path}")
        if ref.is_vin(str(path)):
            from vin_reader import index as vin_index
            native = vin_index(str(path), stamp)
            first = native[0].ns
            indices = list(range(0, len(native), sample_every))
            times = [(native[i].ns - first) / 1e9 for i in indices]
            basis = 'vin_timestamp_native'
        else:
            indices = list(range(0, count, sample_every))
            times = [i / fps for i in indices]
            basis = 'frame_index/fps'
        if not indices or revision(path) != version or ref.version(str(path)) != stamp:
            raise ValueError(f"视频为空或索引期间发生变化 {path}")
        frames = [ref.video_ref(str(path), stamp, i, f'{key}_{i:010d}.jpg') for i in indices]
        if len(indices) < 2:
            return []
        windows = []
        start = 0
        while start < len(indices):
            end_ts = times[start] + window_seconds
            end = start
            while end < len(indices) and times[end] <= end_ts + 1e-9:
                end += 1
            if end - start >= 2:
                windows.append(dict(
                    clip_id=f"{path.stem}-w{start:06d}", video_id=str(path),
                    source_revision=version, fps=fps, timestamp_basis=basis,
                    start_timestamp=times[start], end_timestamp=times[end - 1],
                    frame_paths=frames[start:end], frame_timestamps=times[start:end],
                    source_frame_indices=indices[start:end],
                    event_window=True, sample_every=sample_every,
                    window_seconds=window_seconds, stride_seconds=stride_seconds))
            if end >= len(indices):
                break
            next_ts = times[start] + stride_seconds
            nxt = start + 1
            while nxt < len(indices) and times[nxt] < next_ts:
                nxt += 1
            start = nxt if nxt > start else start + 1
        return windows
    finally:
        cap.release()


def _clip_groups(seq, limit=50, minimum=30):
    n = len(seq)
    if n < minimum:
        return []
    if n <= limit:
        return [seq]
    count = (n + limit - 1) // limit
    if n // count < minimum:
        return [seq]  # e.g. 51-59 frames: no clean 30-50 split
    base, extra = divmod(len(seq), count)
    groups, pos = [], 0
    for i in range(count):
        size = base + (1 if i < extra else 0)
        groups.append(seq[pos:pos + size])
        pos += size
    return groups


def image_clip_records(root, pictures):
    """Group timestamped consecutive images into ~20-frame Clips.

    Old code registered every jpg as a 1-frame Clip. A directory whose file
    stems are numeric timestamps is a sequence: sort by timestamp, split on
    >2s gaps, then split each run into balanced 30-50 frame Clips. Directories
    without timestamped filenames are not Clips (no invented temporal order).
    """
    stamped = []
    for p in pictures:
        try:
            t = float(p.stem)
        except ValueError:
            stamped = []
            break
        stamped.append((t, p))
    if len(stamped) < 2:
        return []
    stamped.sort()
    segments, cur = [], [stamped[0]]
    for t, p in stamped[1:]:
        if t - cur[-1][0] > 2.0:
            segments.append(cur); cur = []
        cur.append((t, p))
    segments.append(cur)
    rev = f"{len(stamped)}:{max(p.stat().st_mtime_ns for _, p in stamped)}"
    items = []
    for seg in segments:
        for group in _clip_groups(seg):
            offset = stamped.index(group[0])
            items.append(dict(clip_id=f"{Path(root).name}-{offset:06d}", video_id=str(root),
                              source_revision=rev, source_type="timestamped_images",
                              start_timestamp=group[0][0], end_timestamp=group[-1][0],
                              frame_paths=[str(p) for _, p in group],
                              frame_timestamps=[t for t, _ in group],
                              source_frame_indices=[stamped.index(x) for x in group]))
    return items


def image_event_windows(root, pictures, sample_every=10, window_seconds=15.0, stride_seconds=7.5):
    """Same overlapping time-window rule as VIN/AVI, applied to timestamped JPG sets."""
    sample_every = max(1, int(sample_every))
    window_seconds = float(window_seconds); stride_seconds = float(stride_seconds)
    if window_seconds <= 0 or stride_seconds <= 0:
        raise ValueError("事件窗口秒数和步长必须大于 0")
    stamped = []
    for p in pictures:
        try:
            stamped.append((float(p.stem), p))
        except ValueError:
            return []
    if len(stamped) < 2:
        return []
    stamped.sort()
    segments, cur = [], [stamped[0]]
    for t, p in stamped[1:]:
        if t - cur[-1][0] > 2.0:
            segments.append(cur); cur = []
        cur.append((t, p))
    segments.append(cur)
    rev = f"{len(stamped)}:{max(p.stat().st_mtime_ns for _, p in stamped)}"
    items = []
    for seg_i, seg in enumerate(segments):
        sampled = seg[::sample_every]
        if len(sampled) < 2:
            continue
        start = 0
        while start < len(sampled):
            end_ts = sampled[start][0] + window_seconds
            end = start
            while end < len(sampled) and sampled[end][0] <= end_ts + 1e-9:
                end += 1
            if end - start >= 2:
                group = sampled[start:end]
                items.append(dict(
                    clip_id=f"{root.name}-e{seg_i}-{start:04d}", video_id=str(root),
                    source_revision=rev, source_type="timestamped_images", event_window=True,
                    sample_every=sample_every, window_seconds=window_seconds,
                    stride_seconds=stride_seconds, start_timestamp=group[0][0],
                    end_timestamp=group[-1][0], frame_paths=[str(p) for _, p in group],
                    frame_timestamps=[t for t, _ in group],
                    source_frame_indices=[stamped.index(x) for x in group]))
            if end >= len(sampled):
                break
            next_ts = sampled[start][0] + stride_seconds
            nxt = start + 1
            while nxt < len(sampled) and sampled[nxt][0] < next_ts:
                nxt += 1
            start = nxt if nxt > start else start + 1
    return items


def run(project, source):
    cv2.setNumThreads(1)
    source = Path(source)
    step = max(1, int(os.environ.get("RAW_INTAKE_STEP") or 1))
    event_mode = os.environ.get("RAW_EVENT_WINDOW") == "1"
    sample_every = max(1, int(os.environ.get("RAW_SAMPLE_EVERY") or 10))
    window_seconds = float(os.environ.get("RAW_WINDOW_SECONDS") or 15)
    stride_seconds = float(os.environ.get("RAW_WINDOW_STRIDE") or 7.5)
    total = 0
    files = 0
    intake_id = os.environ.get("RAW_INTAKE_ID")
    def progress(current):
        if intake_id:
            with clip_flow.db() as c:
                c.execute("INSERT OR REPLACE INTO intake_progress VALUES(?,?,?,?,strftime('%s','now'))",
                          (intake_id,files,total,str(current)))
    for root, dirs, names in os.walk(source):
        dirs.sort()
        pictures = []
        for name in sorted(names):
            path = Path(root) / name
            if path.suffix.lower() in VIDEO_EXTS:
                progress(path)
                if event_mode:
                    items = decode_event_windows(path, sample_every, window_seconds, stride_seconds)
                else:
                    items = decode_video(path, step)
                clip_flow.register_intake_records(project, items)
                total += sum(len(x["frame_paths"]) for x in items)
                files += 1
                progress(path)
            elif path.suffix.lower() in IMAGE_EXTS:
                with Image.open(path) as image:
                    image.verify()
                pictures.append(path)
        if pictures:
            if event_mode:
                items = image_event_windows(Path(root), pictures, sample_every, window_seconds, stride_seconds)
            else:
                pictures = pictures[::step]
                items = image_clip_records(Path(root), pictures)
            if not items:
                print("skip short timestamped image sequence", root, len(pictures), flush=True)
                continue
            clip_flow.register_intake_records(project,items)
            total += len(pictures)
            files += len(pictures)
            progress(root)
        print(root,total,flush=True)
    if not total:
        raise ValueError("未发现视频或图片")
    print("indexed_frames",total,flush=True)


if __name__ == "__main__":
    run(sys.argv[1],sys.argv[2])
