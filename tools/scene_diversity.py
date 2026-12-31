"""Same-source segment diversity deduplication & online human negative-feedback suppression."""
from contextlib import closing
import json
import math
from pathlib import Path
import re
import sqlite3

import numpy as np

if __package__:
    from . import scene_clip_sq8 as clip_sq8
else:
    import scene_clip_sq8 as clip_sq8


def _extract_epoch_seconds(payload_obj) -> float:
    if not isinstance(payload_obj, dict):
        return 0.0
    st = payload_obj.get("start_timestamp")
    if st is not None:
        try:
            val = float(st)
            if val > 1e11:
                val /= 1000.0
            if 1e9 <= val <= 4e9:
                return val
        except (TypeError, ValueError):
            pass
    paths = payload_obj.get("frame_paths") or ()
    if paths:
        stem = Path(str(paths[0])).stem
        m13 = re.search(r"(1[5-9]\d{11})", stem)
        if m13:
            return float(m13.group(1)) / 1000.0
        m10 = re.search(r"(1[5-9]\d{8})(?:\.\d+)?", stem)
        if m10:
            return float(m10.group(0))
    return 0.0


def source_group_key(video: str, payload_obj=None) -> str:
    """Group consecutive clips from the same intersection / 45-second driving window."""
    v = (video or "").strip().replace("\\", "/")
    # Strip trailing slice suffixes such as -0, -30, _clip02 while preserving bag/date folder
    v_base = re.sub(r"(?:[-_](?:clip|seg|part)?\d{1,5})$", "", v, flags=re.IGNORECASE)
    ts = _extract_epoch_seconds(payload_obj)
    if ts > 0.0:
        return f"{v_base}@t{int(ts // 45)}"
    return v_base or v


def max_per_source(goal: int, spec: dict) -> int:
    """Per-source-window hit cap to guarantee road/lighting diversity on finite-goal deliveries."""
    if not isinstance(goal, int) or goal < 6:
        return 0
    if isinstance(spec, dict) and spec.get("allow_same_source"):
        return 0
    custom = spec.get("max_per_source") if isinstance(spec, dict) else None
    if isinstance(custom, int) and custom >= 1:
        return custom
    return max(2, int(math.ceil(goal * 0.10)))


def count_existing_groups(jobs_db, clip_root: Path, job_id: str) -> dict:
    """Count accepted hits per source_group_key for an active finite-goal job."""
    uids = [r[0] for r in jobs_db.execute("SELECT uid FROM hits WHERE job=?", (job_id,)).fetchall()]
    if not uids:
        return {}
    counts = {}
    clips_db_path = (Path(clip_root) / "clips.db").resolve()
    if not clips_db_path.is_file():
        return {}
    if __package__:
        from . import scene_mining as mining
    else:
        import scene_mining as mining
    try:
        with closing(sqlite3.connect(clips_db_path.as_uri() + "?mode=ro", uri=True, timeout=2)) as cdb:
            for i in range(0, len(uids), 200):
                chunk = uids[i:i + 200]
                q = "SELECT c.id, c.video, d.payload FROM clips c LEFT JOIN detail d USING(id) WHERE c.id IN (" + ",".join("?" * len(chunk)) + ")"
                for uid, video, payload in cdb.execute(q, chunk):
                    p_obj = None
                    if payload:
                        try:
                            p_obj = mining._unpack(payload)
                        except Exception:
                            p_obj = None
                    g = source_group_key(video, p_obj)
                    if g:
                        counts[g] = counts.get(g, 0) + 1
    except sqlite3.Error:
        return {}
    return counts


def lookup_clip_group(cdb, uid: str) -> str:
    if __package__:
        from . import scene_mining as mining
    else:
        import scene_mining as mining
    try:
        row = cdb.execute("SELECT c.video, d.payload FROM clips c LEFT JOIN detail d USING(id) WHERE c.id=?", (uid,)).fetchone()
    except sqlite3.Error:
        return uid
    if not row:
        return uid
    p_obj = None
    if row[1]:
        try:
            p_obj = mining._unpack(row[1])
        except Exception:
            p_obj = None
    return source_group_key(row[0], p_obj) or uid


def lookup_clip_groups_batch(clip_root: Path, uids) -> dict:
    clips_db_path = (Path(clip_root) / "clips.db").resolve()
    if not uids or not clips_db_path.is_file():
        return {u: u for u in uids}
    out = {}
    try:
        with closing(sqlite3.connect(clips_db_path.as_uri() + "?mode=ro", uri=True, timeout=2)) as cdb:
            for u in uids:
                out[u] = lookup_clip_group(cdb, u)
    except sqlite3.Error:
        return {u: u for u in uids}
    return out


class FeedbackSuppressor:
    """Suppress candidates near-identical to human-rejected false positives for the same query label."""

    def __init__(self, neg_vecs, pos_vecs, threshold=0.935, margin=0.03):
        self.neg = np.stack(neg_vecs, axis=0) if neg_vecs else None
        self.pos = np.stack(pos_vecs, axis=0) if pos_vecs else None
        self.threshold = float(threshold)
        self.margin = float(margin)

    @property
    def active(self) -> bool:
        return self.neg is not None and len(self.neg) > 0

    def should_suppress(self, vec) -> bool:
        if not self.active or vec is None:
            return False
        v = np.asarray(vec, dtype=np.float32).ravel()
        n = float(np.linalg.norm(v))
        if n <= 1e-8 or v.shape[0] != self.neg.shape[1]:
            return False
        v = v / n
        max_neg = float((self.neg @ v).max())
        if max_neg < self.threshold:
            return False
        if self.pos is not None and len(self.pos) > 0 and self.pos.shape[1] == v.shape[0]:
            max_pos = float((self.pos @ v).max())
            if max_neg < max_pos + self.margin:
                return False
        return True


def build_suppressor(clip_root: Path, cache_root: Path, project: str, label: str, pin: str = "") -> FeedbackSuppressor:
    """Load explicit human positive/negative feedback vectors (strictly read-only)."""
    if cache_root is None or not label:
        return FeedbackSuppressor([], [])
    neg_uids = set()
    pos_uids = set()

    # 1. Read human decisions from scene-jobs.sqlite3 hits for matching project + label
    jpath = Path(clip_root) / "scene-jobs.sqlite3"
    if jpath.is_file():
        try:
            with closing(sqlite3.connect(jpath.as_uri() + "?mode=ro", uri=True, timeout=2)) as jdb:
                for spec_raw, details_raw, jid in jdb.execute("SELECT spec, details, id FROM jobs"):
                    try:
                        sp = json.loads(spec_raw or "{}")
                        dt = json.loads(details_raw or "{}")
                    except ValueError:
                        continue
                    if sp.get("project") != project or dt.get("label") != label:
                        continue
                    for uid, item_raw in jdb.execute("SELECT uid, item FROM hits WHERE job=?", (jid,)):
                        try:
                            hit = json.loads(item_raw)
                        except ValueError:
                            continue
                        dec = hit.get("decision", (hit.get("focus") or {}).get("human"))
                        if dec is False:
                            neg_uids.add(uid)
                        elif dec is True:
                            pos_uids.add(uid)
        except sqlite3.Error:
            pass

    # 2. Read human feedback from model-feedback.sqlite3
    fpath = Path(clip_root) / "model-feedback.sqlite3"
    if fpath.is_file():
        try:
            if __package__:
                from . import model_feedback as mf
            else:
                import model_feedback as mf
            with closing(sqlite3.connect(fpath.as_uri() + "?mode=ro", uri=True, timeout=2)) as fdb:
                tables = {r[0] for r in fdb.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "feedback" in tables:
                    cols = {r[1] for r in fdb.execute("PRAGMA table_info(feedback)")}
                    id_col = "target_id" if "target_id" in cols else ("uid" if "uid" in cols else None)
                    dec_col = "decision" if "decision" in cols else ("accepted" if "accepted" in cols else None)
                    lbl_col = "label" if "label" in cols else None
                    if id_col and dec_col and lbl_col:
                        for uid, dec in fdb.execute(f"SELECT {id_col}, {dec_col} FROM feedback WHERE {lbl_col}=?", (label,)):
                            if dec in (0, False, "reject", "rejected", "false"):
                                neg_uids.add(str(uid))
                            elif dec in (1, True, "accept", "accepted", "true", "confirm"):
                                pos_uids.add(str(uid))
        except Exception:
            pass

    neg_uids -= pos_uids
    if not neg_uids:
        return FeedbackSuppressor([], [])

    neg_vecs = []
    pos_vecs = []
    for uid in sorted(neg_uids)[:128]:
        v = clip_sq8.lookup_clip_vector(cache_root, project, uid, pin)
        if v is not None:
            neg_vecs.append(v)
    for uid in sorted(pos_uids)[:128]:
        v = clip_sq8.lookup_clip_vector(cache_root, project, uid, pin)
        if v is not None:
            pos_vecs.append(v)
    return FeedbackSuppressor(neg_vecs, pos_vecs)
