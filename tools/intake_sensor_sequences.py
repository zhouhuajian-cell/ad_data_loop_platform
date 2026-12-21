#!/usr/bin/env python3
"""Index timestamped camera sequences in a mounted sensor tree without copying media.

- --step N selects every Nth frame (1=all frames; the default).
- Every frame is validated against its LiDAR BIN, annotation XML and calibration.
- One source sequence = one Clip (all selected frames in that Clip).
"""
import argparse
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import clip_flow as flow
from clip_sensor_manifest import manifest, raw_manifest, has_native_annotations


def clip_groups(selected):
    """Group one source sequence into balanced 30-50 frame Clips (no dropped frames)."""
    n = len(selected)
    if n < 30:
        return []
    if n <= 50:
        return [selected]
    count = (n + 49) // 50
    if n // count < 30:
        return [selected]
    base, extra = divmod(n, count)
    groups, pos = [], 0
    for i in range(count):
        size = base + (1 if i < extra else 0)
        groups.append(selected[pos:pos + size])
        pos += size
    return groups


def discover(root):
    # Standard TH/ROOT layout: <scenario>/<sequence>/cam_st_x2f_front; avoiding a
    # recursive walk of every jpg keeps discovery fast on the mounted dataset.
    cams = [p for p in root.glob('*/*/cam_st_x2f_front')
            if p.is_dir() and not any(part.startswith('label_') for part in p.parts)]
    if cams:
        return sorted(cams)
    found = []
    for parent, dirs, files in os.walk(root):
        dirs.sort()
        if os.path.basename(parent) == 'cam_st_x2f_front' and not any(part.startswith('label_') for part in Path(parent).parts):
            found.append(Path(parent))
            dirs.clear()
    return found


def prepare(camera, step):
    """Read + validate one camera directory; return serialisable records (no DB)."""
    seq = sorted((float(p.stem), p) for p in camera.iterdir()
                 if p.is_file() and p.suffix.lower() in ('.jpg', '.jpeg'))
    if not seq:
        return dict(camera=str(camera), skipped=1, error='no_jpg')
    if any(a[0] >= b[0] for a, b in zip(seq, seq[1:])):
        return dict(camera=str(camera), skipped=1, error='duplicate or unordered timestamps')
    picked = seq[::step]
    groups = clip_groups(picked)
    if not groups:
        return dict(camera=str(camera), skipped=1, error='selected_frames_lt_30')
    sensor_root = str(camera.parent)
    st = camera.stat()
    revision = f'{st.st_size}:{st.st_mtime_ns}'
    records = []
    offset = 0
    for group in groups:
        record = dict(clip_id=Path(sensor_root).name + '-' + str(offset), video_id=str(camera),
                      source_revision=revision, sensor_root=sensor_root, native_sensor=True,
                      source_type='timestamped_sensor_images', start_timestamp=group[0][0],
                      end_timestamp=group[-1][0], frame_paths=[str(p) for _, p in group],
                      frame_timestamps=[t for t, _ in group],
                      source_frame_indices=[seq.index(x) for x in group])
        if has_native_annotations(record):
            manifest(record)
            record["sensor_kind"]="GT"
        elif (camera.parent/"lidar_hs_pandar128_topmiddle").is_dir():
            raw_manifest(record)
            record["sensor_kind"]="Lidar"
        else:
            record["sensor_kind"]="Image"
            record.pop("sensor_root")
            record["native_sensor"]=False
        records.append(record)
        offset += len(group)
    return dict(camera=str(camera), records=records, selected=len(picked), total=len(seq))


def scan(project, root, step=1, workers=16):
    root = Path(os.path.realpath(root))
    if not str(root).startswith('/mnt/') or not root.is_dir():
        raise ValueError('sensor root must be a mounted directory')
    if step < 1:
        raise ValueError('--step must be >= 1')
    cams = discover(root)
    print('cameras', len(cams), 'step', step, 'workers', workers, flush=True)
    t0 = time.time()
    done = skipped = errors = 0
    hits = errors_list = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(prepare, c, step) for c in cams]
        for i, fut in enumerate(futures, 1):
            try:
                res = fut.result()
            except Exception as exc:
                errors += 1
                errors_list.append((cams[i-1], str(exc)[:300]))
                print(json.dumps(dict(state='error', camera=str(cams[i-1]), error=str(exc)[:300]), ensure_ascii=False), flush=True)
                continue
            if res.get('error'):
                skipped += 1
                print(json.dumps(dict(state='skipped', camera=res['camera'], reason=res['error']), ensure_ascii=False), flush=True)
                continue
            camera = Path(res['camera'])
            sensor_root = camera.parent
            try:
                flow.register_intake_records(project, res['records'])
                done += 1
                hits.extend(res['records'])
                if done % 50 == 0 or done <= 2:
                    print(json.dumps(dict(state='indexed', sequence=str(sensor_root), clips=len(res['records']),
                                          frames=res['selected'], total_frames=res['total']), ensure_ascii=False), flush=True)
            except Exception as exc:
                errors += 1
                errors_list.append((camera, str(exc)[:300]))
                print(json.dumps(dict(state='error', camera=str(camera), error=str(exc)[:300]), ensure_ascii=False), flush=True)
    print(json.dumps(dict(state='finished', sequences=done, skipped=skipped, errors=errors,
                          clips=len(hits), frames=sum(len(r['frame_paths']) for r in hits),
                          seconds=round(time.time()-t0, 1)), ensure_ascii=False), flush=True)
    if errors:
        raise SystemExit(1)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('project')
    p.add_argument('root')
    p.add_argument('--step', type=int, default=1, help='keep every Nth annotated frame (default 1 = all)')
    p.add_argument('--workers', type=int, default=16)
    a = p.parse_args()
    scan(a.project, a.root, a.step, a.workers)
