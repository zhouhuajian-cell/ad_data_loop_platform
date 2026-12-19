"""Decode actual video frames into immutable, source-linked Clip records."""
import hashlib
import json
import os
import sys
from pathlib import Path

import cv2
from PIL import Image

import clip_flow

VIDEO_EXTS = {".avi", ".mp4", ".mkv", ".mov"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png"}


def revision(path):
    st = path.stat()
    return f"{st.st_size}:{st.st_mtime_ns}"


def records(path, version, frames, times, fps):
    for start in range(0, len(frames), 20):
        stop = min(start + 20, len(frames))
        yield dict(clip_id=f"{path.stem}-{start:08d}", video_id=str(path),
                   source_revision=version, fps=fps,
                   start_timestamp=times[start], end_timestamp=times[stop - 1],
                   frame_paths=frames[start:stop], frame_timestamps=times[start:stop],timestamp_basis="frame_index/fps")


def decode_video(path):
    version = revision(path)
    key = hashlib.sha256((str(path) + "|" + version).encode()).hexdigest()
    folder = clip_flow.ROOT / "extracted" / key
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / "manifest.json"
    if manifest.exists():
        data = json.loads(manifest.read_text())
        if all(Path(f).is_file() for f in data["frames"]):
            return list(records(path, version, data["frames"], data["times"], data["fps"]))
    cap = cv2.VideoCapture(str(path))
    try:
        fps = float(cap.get(cv2.CAP_PROP_FPS))
        if not cap.isOpened() or not 0 < fps < 1000:
            raise ValueError(f"无法读取视频 FPS {path}")
        expected = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        frames, times = [], []
        index = 0
        last = -1.0
        while True:
            ok, image = cap.read()
            if not ok:
                break
            timestamp = index / fps
            if timestamp >= last + .5 - 1e-7:
                output = folder / f"{index:010d}.png"
                if not cv2.imwrite(str(output), image):
                    raise OSError(f"抽帧写入失败 {output}")
                frames.append(str(output))
                times.append(timestamp)
                last = timestamp
            index += 1
        if expected > 0 and index < expected - 1:
            raise ValueError(f"视频解码提前结束 {path}: {index}/{expected}")
        if not frames or revision(path) != version:
            raise ValueError(f"视频为空或抽帧期间发生变化 {path}")
        tmp = manifest.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(frames=frames,times=times,fps=fps)),encoding="utf8")
        tmp.replace(manifest)
        return list(records(path, version, frames, times, fps))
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
