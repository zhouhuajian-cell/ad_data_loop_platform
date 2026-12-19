#!/usr/bin/env python3
"""Register a raw image directory using ad_mining's authoritative clip windowing."""
import json
import os
import sys

sys.path.insert(0, "/opt/ad_mining")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main(root, project, out_dir):
    import clip_service
    from mining_bridge import scan_source_meta
    exts = (".jpg", ".jpeg", ".png")
    dirs = []
    if any(f.lower().endswith(exts) for f in os.listdir(root)):
        dirs = [root]
    else:
        for base, subdirs, files in os.walk(root):
            if os.path.relpath(base, root).count(os.sep) > 3:
                subdirs[:] = []
                continue
            if any(f.lower().endswith(exts) for f in files):
                dirs.append(base)
                subdirs[:] = []
    meta = []
    for d in dirs[:200]:
        for f in sorted(os.listdir(d)):
            if f.lower().endswith(exts):
                p = os.path.join(d, f)
                meta.append({"id": p, "path": p, "filename": f})
    # Uses AD_SEQ_GAP_MS / AD_SEQ_IDX_GAP / clip_seconds / AD_SEQ_MIN_FRAMES
    # exactly as the original ad_mining indexing pipeline.
    clips = clip_service.build_seq_clips(meta, clip_size=30, project=project)
    if not clips:
        return {"ok": False, "error": "未识别到连续帧序列（需要 ad_mining 支持的命名与连续间隔）"}
    os.makedirs(out_dir, exist_ok=True)
    json.dump(clips, open(os.path.join(out_dir, "clips.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(scan_source_meta(root), open(os.path.join(out_dir, "source_meta.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    return {"ok": True, "clips": len(clips), "frames": sum(len(c.get("frame_paths") or []) for c in clips),
            "zero_copy": True, "windowing": "ad_mining.clip_service"}


if __name__ == "__main__":
    try:
        print(json.dumps(main(sys.argv[1], sys.argv[2], sys.argv[3]), ensure_ascii=False))
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)[:400]}, ensure_ascii=False))
        sys.exit(1)
