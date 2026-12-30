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
from contextlib import closing, ExitStack, contextmanager
from pathlib import Path
import cv2
import fcntl
import re
import subprocess
import traceback
from functools import lru_cache
import numpy as np

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))
import source_frames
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
    if len(set(codes)) != 35: raise ValueError("invalid taxonomy")
    return {c: OFFICIAL_35_NAMES.get(c, c) for c in codes}


ROOT = Path("/data/avsynth/state/frame_screen")
CONFIG = Path("/opt/ue5_synth/configs/tsr_sem_live.json")
DB = "fine35-2.sqlite3"


def settings(mode=None):
    cfg = json.loads(CONFIG.read_bytes())
    engine = os.getenv("UE5_TSR_SEM_ENGINE", cfg["active_engine"]).strip().lower()
    mode = (mode or os.getenv("UE5_TSR_SEM_MODE", cfg["default_mode"])).strip().lower()
    if engine not in ("legacy", "rc16") or mode not in ("lite", "full"):
        raise ValueError("invalid semantic engine or mode")
    return engine, mode if engine == "rc16" else "legacy"


class SignNet:
    def __init__(self):
        from tsr_sem_rc16 import _wire_paths
        _wire_paths()
        from rc15_learn import SIGNS, INIT, load_model
        from rc15_measure import CODES
        self.codes = list(CODES)
        self.model = load_model(SIGNS / "run/final.pt", INIT).eval()

    def classify(self, im, boxes, **kwargs):
        import torch
        from rc12_signnet import crop, normalize
        pixels = np.stack([crop(im, box) for box in boxes])
        with torch.inference_mode():
            scores = self.model(normalize(torch.from_numpy(pixels)))[:, :36].softmax(1)
        return [dict(code=self.codes[int(x.argmax())], conf=float(x.max())) for x in scores]


@lru_cache(maxsize=2)
def model(engine):
    return SignNet() if engine == "legacy" else RC16SemanticEngine(default_mode="lite")


def local_folder(folder):
    folder = folder.absolute()
    if folder.resolve(strict=True) != folder or not folder.is_dir():
        raise ValueError("unsafe output path")
    fs = subprocess.check_output(["findmnt", "-T", str(folder), "-no", "FSTYPE"], text=True)
    if fs.strip() not in ("ext4", "xfs", "btrfs"):
        raise ValueError("local disk required")
    return folder


def country_for(row, default):
    parts = Path(row["path"]).parts
    return row.get("country") or default or next(
        (p for p in reversed(parts) if re.fullmatch("[A-Z]{2}", p)), "")


def predict(row, eng, mode, names, version, country):
    boxes = [h["box"] for h in row["hits"]]
    raw = source_frames.read_bytes(row["path"])
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("source changed")
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if im is None or im.shape[:2] != (row.get("height", im.shape[0]), row.get("width", im.shape[1])):
        raise ValueError("invalid source dimensions")
    try:
        extra = {}
        if isinstance(eng, RC16SemanticEngine) and mode == "lite":
            extra["qualities"] = [float(h.get("score") or 0) for h in row["hits"]]
        predictions = eng.classify(im, boxes, country=country_for(row, country), mode=mode, **extra)
    except Exception as exc:
        raise InferenceError("model inference failed") from exc
    if len(predictions) != len(boxes) or not boxes:
        raise ValueError("box count mismatch")
    result = []
    for box, pred in zip(boxes, predictions):
        code = pred["code"]
        if code == "Hard_recog":
            code = "Other"
        score = float(pred["conf"])
        if code not in names or not 0 <= score <= 1 or list(pred.get("box", box)) != box:
            raise ValueError("invalid semantic result")
        result.append(dict(fine_code=code, fine_conf=score, fine_model=version,
                           review_box=box, sem_mode=mode,
                           fine_decision=pred.get("decision", "legacy"),
                           fine_bucket="Other" if code=="Other" else "target"))
    return result


@contextmanager
def closing_fd(folder):
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    try:
        yield fd
    finally:
        os.close(fd)


def run_job(job_dir, rows, detector_sha, country="", mode=None, *, automatic=False):
    folder = local_folder(job_dir)
    if job_dir.parent == ROOT and not (folder / "status.json").is_file(): raise ValueError("missing job")
    if not rows or not re.fullmatch("[a-f0-9]{64}", detector_sha):
        raise ValueError("empty job or invalid detector")
    with closing_fd(folder) as fd:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if automatic and (folder / DB).exists():
            return
        engine, selected = settings(mode)
        if engine == "rc16":
            from rc16_abstain import bank
            bank()  # A broken policy must never silently switch to an unguarded model.
        try:
            return publish(folder, rows, detector_sha, country, engine, selected, automatic)
        except InferenceError:
            if engine != "rc16":
                raise
            traceback.print_exc()
            model.cache_clear()
            print("SignNet fallback", folder.name, flush=True)
            return publish(folder, rows, detector_sha, country, "legacy", "legacy", automatic)


class InferenceError(RuntimeError):
    pass


def report(folder, **values):
    """Report aggregate review progress only. Never expose source paths or predictions."""
    if folder.parent != ROOT or not re.fullmatch("[a-f0-9]{32}", folder.name):
        return
    target = Path("/opt/ue5_synth/dashboard/static/rc16") / (folder.name + ".json")
    try:
        from tempfile import NamedTemporaryFile
        with NamedTemporaryFile(dir=target.parent, delete=False) as stream:
            stream.write(json.dumps(values).encode())
        os.replace(stream.name, target)
    except OSError:
        traceback.print_exc()



def publish(folder, rows, detector, country, engine, mode, automatic):
    names = load_35_classes()
    version = ("rc16sem-lite-v3" if mode == "lite" else "rc16sem-full-v2") if engine == "rc16" else "signnet-base-v1"
    fingerprint = hashlib.sha256(json.dumps([rows, country, detector, version],
                                            sort_keys=True).encode()).hexdigest()
    tmp = folder / f".fine35-{fingerprint}.partial"
    if tmp.is_symlink() or (tmp.exists() and tmp.stat().st_nlink != 1):
        raise ValueError("unsafe checkpoint")
    binding = dict(job=folder.name, detector=detector, classes=names, version=version, review_only=True)
    if automatic: report(folder, version=version, done=0, total=len(rows))
    start = time.monotonic()
    total = 0
    with closing(sqlite3.connect(str(tmp))) as db:
        db.execute("CREATE TABLE IF NOT EXISTS metadata(name TEXT PRIMARY KEY,value TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS predictions(id TEXT PRIMARY KEY,result TEXT)")

        with ExitStack() as stack:
            try:
                eng = model(engine)
                if mode == "full":
                    stack.enter_context(eng.full_session())
            except Exception as exc:
                raise InferenceError("model load failed") from exc
            for i, row in enumerate(rows, 1):
                boxes = [h["box"] for h in row["hits"]]
                token = row["sha256"] + ":" + hashlib.sha256(
                    json.dumps(boxes, separators=(",", ":")).encode()).hexdigest()
                saved = db.execute("SELECT result FROM predictions WHERE id=?", (token,)).fetchone()
                if saved:
                    result = json.loads(saved[0])
                else:
                    result = predict(row, eng, mode, names, version, country)
                    db.execute("INSERT INTO predictions VALUES (?,?)", (token, json.dumps(result)))
                if not result or len(result) != len(boxes):
                    raise ValueError("incomplete checkpoint")
                total += len(result)
                if i % 32 == 0:
                    db.commit()
                    if automatic: report(folder, version=version, done=i, total=len(rows))
                    print(folder.name, version, i, len(rows), flush=True)
        if db.execute("SELECT count(*) FROM predictions").fetchone()[0] != len(rows):
            raise ValueError("duplicate or missing rows")
        progress = dict(completed=True, mode=mode, errors=0, updated=time.strftime("%F %T"),
                        elapsed_s=round(time.monotonic()-start, 2))
        for key, data in (("binding", binding), ("progress", progress)):
            db.execute("INSERT OR REPLACE INTO metadata VALUES (?,?)", (key, json.dumps(data)))
        db.commit()
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("database integrity failure")
    if (folder / "status.json").exists() or automatic:
        state = json.loads((folder / "status.json").read_bytes())
        if (state["config"]["tsr_route"]["sha256"] != detector or state["id"] != folder.name
                or state["state"] not in ("review", "ready")
                or json.loads((folder / "rows.json").read_bytes()) != rows):
            raise ValueError("job changed before publication")
    if automatic:
        os.link(tmp, folder / DB)
        tmp.unlink()
        report(folder, version=version, done=len(rows), total=len(rows), published=True)
    else:
        os.replace(tmp, folder / DB)
    return dict(job=folder.name, db=str(folder / DB), version=version, frames=len(rows), boxes=total, **progress)


def watch():
    since = float(Path("/var/lib/ue5-rc16/since").read_text())
    retries = {}
    while True:
        for path in sorted(ROOT.glob("*/status.json")):
            folder = path.parent
            if not re.fullmatch("[0-9a-f]{32}", folder.name) or (folder / DB).exists():
                continue
            failures, retry = retries.get(folder, (0, 0))
            if time.monotonic() < retry:
                continue
            try:
                state = json.loads(path.read_bytes())
                route = state["config"].get("tsr_route")
                if not route or state["created"] < since or state["state"] not in ("review", "ready"):
                    continue
                rows = json.loads((folder / "rows.json").read_bytes())
                if rows:
                    print("start", folder.name, len(rows), flush=True)
                    print(run_job(folder, rows, route["sha256"], automatic=True), flush=True)
            except Exception:
                traceback.print_exc()
                retries[folder] = failures+1, time.monotonic()+min(900, 10*2**min(failures, 7))
                report(folder, retries=failures+1)
                print("retry", folder.name, failures+1, flush=True)
        time.sleep(4)


def main():
    if sys.argv[1:] == ['--watch']:
        return watch()
    ap = argparse.ArgumentParser(description="Run RC16sem 35-class overlay (fine35-2.sqlite3) on a TSR job")
    ap.add_argument("--job-dir", required=True, help="Job directory on local disk")
    ap.add_argument("--rows-json", required=True, help="JSON list of {sha256, path, country, hits:[{box,label,score}]}")
    ap.add_argument("--detector-sha", required=True, help="Detector sha256 matching state.config.tsr_route.sha256")
    ap.add_argument("--country", default="")
    ap.add_argument("--mode", default=None, choices=("lite", "full"))
    args = ap.parse_args()

    rows = json.loads(Path(args.rows_json).read_text(encoding="utf-8"))
    summary = run_job(Path(args.job_dir), rows, args.detector_sha, country=args.country, mode=args.mode)
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
