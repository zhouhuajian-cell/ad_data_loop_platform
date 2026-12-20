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


def decode_video(path):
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
            step=max(1,math.ceil((.5-1e-7)*fps))
            indices=list(range(0,count,step))
            times=[i/fps for i in indices]
            basis='frame_index/fps'
        if not indices or revision(path)!=version or ref.version(str(path))!=stamp:
            raise ValueError(f"视频为空或索引期间发生变化 {path}")
        frames=[ref.video_ref(str(path),stamp,i,f'{key}_{i:010d}.jpg') for i in indices]
        return list(records(path,version,frames,times,fps,indices,basis))
    finally:
        cap.release()


def run(project, source):
    cv2.setNumThreads(1)
    source = Path(source)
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
                items = decode_video(path)
                clip_flow.register_intake_records(project, items)
                total += sum(len(x["frame_paths"]) for x in items)
                files += 1
                progress(path)
            elif path.suffix.lower() in IMAGE_EXTS:
                with Image.open(path) as image:
                    image.verify()
                pictures.append(path)
        # Still frames are independent unless an original sequence is registered.
        # Do not invent a temporal sequence for arbitrary filenames.
        if pictures:
            items = [dict(clip_id=p.stem,video_id=str(p),source_revision=revision(p),
                          start_timestamp=0,end_timestamp=0,frame_paths=[str(p)],
                          frame_timestamps=[0]) for p in pictures]
            clip_flow.register_intake_records(project,items)
            total += len(items)
            files += len(items)
            progress(root)
        print(root,total,flush=True)
    if not total:
        raise ValueError("未发现视频或图片")
    print("indexed_frames",total,flush=True)


if __name__ == "__main__":
    run(sys.argv[1],sys.argv[2])
