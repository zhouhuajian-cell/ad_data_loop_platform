"""Build a zero-copy pool of complete, calibrated sensor clips."""
import json
import os
import sys
import time
from pathlib import Path
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "dashboard"))
import clip_flow
import clip_task_api
from mining_bridge import _write_pool_atomic


def build(manifest_path):
    with open(manifest_path, encoding="utf8") as file:
        pool = json.load(file)
    params = pool["filters"]
    target = pool["target_clips"]
    quotas = {"白天": int(params.get("day_quota") or 0),
              "夜晚": int(params.get("night_quota") or 0)}
    counts = dict.fromkeys(quotas, 0)
    entries = []
    frames = []
    errors = []
    last_save = 0.0
    for uid in clip_flow.project_clip_ids(pool["project"], params.get("tag_filters")):
        if len(entries) >= target:
            break
        pool["scanned_count"] += 1
        try:
            with clip_flow.db() as db:
                item = clip_flow.source(db, uid)
                lineage = clip_flow.evidence_lineage(db, uid)
            if not item.get("native_sensor"):
                raise ValueError("缺少原始多传感器序列")
            tags = (lineage or {}).get("accepted_tags", {}).get("time", [])
            bucket = next((name for name in quotas if name in tags), "")
            if sum(quotas.values()) and (not bucket or counts[bucket] >= quotas[bucket]):
                continue
            info = clip_task_api.resolve_indexed_sensor_clip(uid, pool["module"].lower())
            if pool["module"] == "OBJ":
                for path in item["frame_paths"]:
                    stem = Path(path).stem
                    if not os.path.isfile(os.path.join(info["path"], "lidar_hs_pandar128_topmiddle", stem+".bin")):
                        raise ValueError("缺少逐帧 BIN 点云")
            if info["frames"] != len(item["frame_paths"]):
                raise ValueError("传感器帧数与原始片段不一致")
            times = clip_flow.frame_times(item, pool["project"])
            with Image.open(item["frame_paths"][0]) as image:
                width, height = image.size
            entries.append(info)
            if bucket:
                counts[bucket] += 1
            frames.extend(dict(asset_id=uid+"_"+str(i), clip_uid=uid, clip_frame=i,
                               path=path, name=os.path.basename(path), time_tag=bucket,
                               boxes=[], width=width, height=height,
                               frame_timestamp=times[i], source_video=info.get("source_video"),
                               evidence_revision=info["evidence_revision"],
                               evidence_source_hash=info["evidence_source_hash"])
                          for i, path in enumerate(item["frame_paths"]))
        except (ValueError, KeyError, OSError) as exc:
            pool["quality_dropped"] += 1
            if len(errors) < 10:
                errors.append(str(exc))
        pool.update(clip_entries=entries, clip_count=len(entries), frames=frames,
                    frame_count=len(frames), common_dir=entries[0]["path"] if entries else "")
        if time.monotonic() - last_save >= 1.5:
            _write_pool_atomic(manifest_path, pool)
            last_save = time.monotonic()
    pool.update(state="done" if entries else "failed", error="" if entries else "没有合格的多传感器 Clip",
                quality_summary=dict(valid_count=len(entries), day_missing=max(0,quotas["白天"]-counts["白天"]),
                                     night_missing=max(0,quotas["夜晚"]-counts["夜晚"]),
                                     shortfall=target-len(entries), preflight_errors=errors))
    _write_pool_atomic(manifest_path, pool)


if __name__ == "__main__":
    build(sys.argv[1])
