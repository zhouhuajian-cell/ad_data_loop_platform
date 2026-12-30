#!/usr/bin/env python3
"""Production TSR 35-Class Semantic Runner (RC16sem -> fine35-2.sqlite3).

Writes 100% fine35.py-compatible overlay SQLite (`fine35-2.sqlite3`) for any TSR mining/cleaning job
without modifying raw detector hits (`RC10M + QC3`) or human review votes (`tsr-human.sqlite3`).

Defaults:
- UE5_TSR_SEM_ENGINE=rc16 (set to 'legacy' to rollback)
- UE5_TSR_SEM_MODE=lite   (115 MiB VRAM; pass --mode full for offline precision mining/delivery,
                           which uses full_session() and frees ~2.17 GB VRAM immediately on exit)
"""
import argparse
import hashlib
import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
import cv2

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
from tsr_sem_rc16 import RC16SemanticEngine, RC15_ROOT

OFFICIAL_35_NAMES = {
    "Other": "其他标牌",
    "max_speed": "最高限速",
    "non_speed": "解除限速",
    "E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE": "限速区域",
    "E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL": "解除限速区域",
    "E_SIGN_ALL_RESTRICTIONS_END": "解除所有限制",
    "Ban_NoEntry": "禁止驶入",
    "Ban_NoPass": "禁止通行",
    "Ban_Stop": "停车让行",
    "Ban_Overtaking": "禁止超车",
    "Ban_Cancel_Overtaking": "解除禁止超车",
    "Ban_TurnLeft": "禁止左转",
    "Ban_TurnRight": "禁止右转",
    "Ban_Turn": "禁止掉头",
    "Ban_Straight": "禁止直行",
    "Ban_NoTrucks": "禁止货车通行",
    "E_SIGN_PROHIBITION_NO_OVERTAKING_BY_TRUCKS": "禁止货车超车",
    "E_SIGN_PROHIBITION_NO_OVERTAKING_BY_TRUCKS_END": "解除禁止货车超车",
    "E_SIGN_NO_LEFT_OR_RIGHT_TURN": "禁止左右转",
    "Warning_SideWalk": "注意行人",
    "Warning_Child": "注意儿童",
    "Warning_ConstructionSign": "前方施工",
    "WARNING_TURNLEFT": "向左急弯",
    "WARNING_TURNRIGHT": "向右急弯",
    "Warning_ContinuousTurns": "连续弯路",
    "Warning_Cross": "交叉路口",
    "Warning_Merging": "注意合流",
    "E_SIGN_GUIDE_HIGHWAY_START": "高速公路起点",
    "E_SIGN_GUIDE_HIGHWAY_END": "高速公路终点",
    "E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_START": "快速路起点",
    "E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END": "快速路终点",
    "E_SIGN_CITY_LIMIT": "城市起点",
    "E_SIGN_CITY_LIMIT_CANCEL": "城市终点",
    "E_SIGN_RESIDENTIAL_ZONE_START": "居住区起点",
    "E_SIGN_RESIDENTIAL_ZONE_END": "居住区终点",
    "E_SIGN_PEDESTRIAN_ZONE_END": "步行区终点",
    "E_SIGN_BICYCLE_STREET_END": "自行车道终点",
}


def load_35_classes():
    """Return exact 35-class dict {code: zh_name} matching fine35.py contract (len == 35)."""
    tax_path = RC15_ROOT / "code" / "rc12_36.json"
    codes = [c["code"] for c in json.loads(tax_path.read_text(encoding="utf-8"))["classes"] if c["code"] != "Hard_recog"]
    assert len(codes) == 35, f"Expected 35 classes, got {len(codes)}"
    return {c: OFFICIAL_35_NAMES.get(c, c) for c in codes}


def run_job(job_dir: Path, rows: list, detector_sha: str, country: str = "AT", mode: str = None):
    use_engine = os.environ.get("UE5_TSR_SEM_ENGINE", "rc16").strip().lower()
    use_mode = (mode or os.environ.get("UE5_TSR_SEM_MODE", "lite")).strip().lower()
    if use_engine != "rc16":
        raise RuntimeError(f"Rollback active: UE5_TSR_SEM_ENGINE={use_engine}")
    if use_mode not in ("lite", "full"):
        raise ValueError(f"Invalid mode: {use_mode}")

    names = load_35_classes()
    version = f"rc16sem-{use_mode}-v1"
    eng = RC16SemanticEngine(default_mode="lite")

    db_path = job_dir / "fine35-2.sqlite3"
    tmp_path = job_dir / f".fine35-2.sqlite3.tmp.{os.getpid()}"
    if tmp_path.exists():
        tmp_path.unlink()

    binding = {
        "job": job_dir.name,
        "detector": detector_sha,
        "classes": names,
        "version": version,
        "review_only": True,
    }

    t0 = time.time()
    done = errors = total_boxes = 0

    def _process(conn):
        nonlocal done, errors, total_boxes
        for row in rows:
            hits = row.get("hits") or []
            sha = row["sha256"]
            token = sha + ":" + hashlib.sha256(
                json.dumps([h["box"] for h in hits], separators=(",", ":")).encode()
            ).hexdigest()
            if not hits:
                conn.execute("INSERT OR REPLACE INTO predictions(id, result) VALUES (?, ?)", (token, "[]"))
                done += 1
                continue
            im = cv2.imread(str(row["path"]))
            if im is None:
                errors += 1
                continue
            boxes = [h["box"] for h in hits]
            preds = eng.classify(im, boxes, country=row.get("country") or country, mode=use_mode)
            out_list = []
            for h, p in zip(hits, preds):
                code = p["code"] if p["code"] in names else "Other"
                out_list.append({
                    "fine_code": code,
                    "fine_conf": p["conf"],
                    "fine_model": version,
                    "review_box": h["box"],
                    "sem_mode": use_mode,
                })
            conn.execute(
                "INSERT OR REPLACE INTO predictions(id, result) VALUES (?, ?)",
                (token, json.dumps(out_list, ensure_ascii=False, separators=(",", ":"))),
            )
            done += 1
            total_boxes += len(out_list)

    with closing(sqlite3.connect(str(tmp_path), timeout=15)) as conn, conn:
        conn.execute("CREATE TABLE metadata(name TEXT PRIMARY KEY, value TEXT)")
        conn.execute("CREATE TABLE predictions(id TEXT PRIMARY KEY, result TEXT)")
        conn.execute("INSERT INTO metadata(name, value) VALUES (?, ?)", ("binding", json.dumps(binding, ensure_ascii=False)))

        if use_mode == "full":
            with eng.full_session():
                _process(conn)
        else:
            _process(conn)

        progress = {
            "completed": errors == 0 and done == len(rows),
            "mode": use_mode,
            "errors": errors,
            "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
            "elapsed_s": round(time.time() - t0, 2),
        }
        conn.execute("INSERT INTO metadata(name, value) VALUES (?, ?)", ("progress", json.dumps(progress, ensure_ascii=False)))

    os.replace(tmp_path, db_path)
    return {
        "ok": True,
        "db": str(db_path),
        "version": version,
        "mode": use_mode,
        "done": done,
        "boxes": total_boxes,
        "errors": errors,
        "elapsed_s": round(time.time() - t0, 2),
    }


def main():
    ap = argparse.ArgumentParser(description="Run RC16sem 35-class overlay (fine35-2.sqlite3) on a TSR job")
    ap.add_argument("--job-dir", required=True, help="Job directory on local disk")
    ap.add_argument("--rows-json", required=True, help="JSON list of {sha256, path, country, hits:[{box,label,score}]}")
    ap.add_argument("--detector-sha", required=True, help="Detector sha256 matching state.config.tsr_route.sha256")
    ap.add_argument("--country", default="AT")
    ap.add_argument("--mode", default=None, choices=("lite", "full"))
    args = ap.parse_args()

    rows = json.loads(Path(args.rows_json).read_text(encoding="utf-8"))
    summary = run_job(Path(args.job_dir), rows, args.detector_sha, country=args.country, mode=args.mode)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
