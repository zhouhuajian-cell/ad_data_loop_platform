"""Two-pass micro-batch staging for unindexed clips, open-vocab semantics, and crowd tiling.

Pass A runs detector/grounding/SigLIP once across a 32-clip window and caches ephemeral
proposals in local ext4 vector_cache/hybrid_stage.sqlite. Pass B runs Qwen2-VL-7B vote
continuously across the staged window without per-clip 60s Hub model-switch cooldowns.
Never writes to clips.db or network shares.
"""
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import time
import zlib

if __package__:
    from . import (
        clip_evidence as ce,
        scene_clip_sq8 as clip_sq8,
        scene_group_link as group_link,
        scene_language as language,
        scene_lidar as lidar,
        scene_mining as mining,
        scene_pixel as pixel,
        scene_raw as raw,
    )
else:
    import clip_evidence as ce
    import scene_clip_sq8 as clip_sq8
    import scene_group_link as group_link
    import scene_language as language
    import scene_lidar as lidar
    import scene_mining as mining
    import scene_pixel as pixel
    import scene_raw as raw

DB_NAME = "hybrid_stage.sqlite"
STAGE_VERSION = "two-pass-1.0"


def open_vocab_labels(plan: dict) -> dict:
    labels = {
        t: t
        for b in plan.get("branches", ())
        for t in b.get("targets", ()) + b.get("exclude", ())
        if t not in language.TRACKED and t != "speed_bump"
    }
    return labels


def is_crowd_plan(plan: dict) -> bool:
    return any(
        "person" in b.get("targets", ()) and (b.get("rule", {}).get("cluster") or b.get("rule", {}).get("count", 1) >= 4)
        for b in plan.get("branches", ())
    )


def _stage_key(uid: str, src_hash: str, pin: str, plan: dict, tile_crowds: bool = False) -> str:
    open_lbls = sorted(open_vocab_labels(plan).items())
    env_fields = sorted(raw.fields(plan))
    bump = any("speed_bump" in b.get("targets", ()) + b.get("exclude", ()) for b in plan.get("branches", ()))
    payload = [STAGE_VERSION, raw.VERSION, uid, src_hash, pin, open_lbls, env_fields, bump, bool(tile_crowds)]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()


def _open_db(cache_root: Path, write=False):
    if cache_root is None:
        return None
    if write:
        cache_root.mkdir(parents=True, exist_ok=True)
    dbpath = cache_root / DB_NAME
    if dbpath.is_symlink():
        raise ValueError("unsafe stage cache path")
    if not write and not dbpath.is_file():
        return None
    uri = dbpath.as_uri() + ("?mode=rwc" if write else "?mode=ro")
    db = sqlite3.connect(uri, uri=True, timeout=8)
    if write:
        db.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS staged_clips(
                k TEXT PRIMARY KEY,
                uid TEXT NOT NULL,
                src_hash TEXT NOT NULL,
                blob BLOB NOT NULL,
                updated REAL NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_staged_updated ON staged_clips(updated);
        """)
    return db


def _serialize_clip(clip: dict, extra_tracks=None) -> bytes:
    snap = {
        k: clip[k]
        for k in ("times", "tracks", "context", "vehicle_proposals", "tags",
                  "inferred_tags", "environment_margins", "presets", "revision")
        if k in clip
    }
    snap["frames"] = [
        {k: v for k, v in f.items() if k not in ("path", "source_version")}
        for f in clip["frames"]
    ]
    if clip.get("sensor_source"):
        snap["sensor_source"] = clip["sensor_source"]
    if extra_tracks is not None:
        snap["extra_tracks"] = extra_tracks
    return zlib.compress(json.dumps(snap, ensure_ascii=False).encode("utf-8"), level=6)


def load_staged_clip(cache_root: Path, row, pin: str, plan: dict, held: set, counts, tile_crowds: bool = False):
    """Reconstruct a Pass-A staged clip for Pass-B 7B voting without touching GPU."""
    db = _open_db(cache_root, write=False)
    if db is None:
        return None
    try:
        k = _stage_key(row["id"], row["src_hash"], pin, plan, tile_crowds=tile_crowds)
        rec = db.execute("SELECT blob FROM staged_clips WHERE k=? AND src_hash=?", (k, row["src_hash"])).fetchone()
        if not rec:
            return None
        snap = json.loads(zlib.decompress(rec[0]).decode("utf-8"))
    except Exception:
        return None
    finally:
        db.close()

    if any(f.get("source_sha256") in held for f in snap.get("frames", ())):
        counts["reserved"] += 1
        return "RESERVED"

    item = mining._unpack(row["payload"])
    paths = item.get("frame_paths") or []
    if len(paths) != len(snap.get("frames", ())):
        return None
    versions = {}
    frames = []
    for f, p in zip(snap["frames"], paths):
        src_root = p.split("/.ad-ref-v1/", 1)[0]
        if src_root not in versions:
            versions[src_root] = ce.frame_version(p)
        frames.append(dict(f, path=p, source_version=versions[src_root]))

    clip = dict(
        snap,
        uid=row["id"],
        source_hash=row["src_hash"],
        group=row["video"],
        project=row["project"],
        frames=frames,
        raw=True,
        policy=raw.VERSION,
    )
    counts["two_pass_reused"] += 1
    return clip


def load_staged_extras(cache_root: Path, row, pin: str, plan: dict, tile_crowds: bool = False):
    """Load Pass-A open-vocab or horizon-tile extra tracks for an already-evidenced clip."""
    db = _open_db(cache_root, write=False)
    if db is None:
        return None
    try:
        k = _stage_key(row["id"], row["src_hash"], pin, plan, tile_crowds=tile_crowds)
        rec = db.execute("SELECT blob FROM staged_clips WHERE k=? AND src_hash=?", (k, row["src_hash"])).fetchone()
        if not rec:
            return None
        snap = json.loads(zlib.decompress(rec[0]).decode("utf-8"))
        return snap.get("extra_tracks")
    except Exception:
        return None
    finally:
        db.close()


def _apply_crowd_tiling(clip: dict, plan: dict, model) -> list:
    """Run horizon-band pedestrian tiling ONLY on borderline 1..3 person clips; gate LiDAR with 3D links."""
    person_per_frame = Counter()
    for tr in clip.get("tracks", ()):
        for d in tr:
            if (d.get("raw_label") or d.get("label")) == "person" and d.get("score", 1.0) >= 0.35:
                person_per_frame[d["frame"]] += 1
    peak = max(person_per_frame.values(), default=0)
    if not (1 <= peak <= 3):
        return []
    orig_hit = bool(language.language_events(clip, plan))
    if orig_hit:
        return []
    before_len = len(clip["tracks"])
    added = pixel.augment(clip, model)
    if not added:
        return []
    extra = clip["tracks"][before_len:]
    tile_events = language.language_events(clip, plan)
    if not tile_events:
        del clip["tracks"][before_len:]
        return []
    # When raw LiDAR exists, require 3D ego-compensated bipartite multi-frame person links to prevent tile FPs
    if lidar.has_lidar(clip) and clip.get("sensor_source"):
        obs_frames = sorted({d["frame"] for tr in extra for d in tr})
        if lidar.measure_frames(clip, obs_frames, need_pose=True):
            per_f = [
                [d for tr in clip["tracks"] for d in tr if d["frame"] == fi and (d.get("raw_label") or d.get("label")) == "person"]
                for fi in obs_frames
            ]
            req = max((b.get("rule", {}).get("count", 4) for b in plan["branches"]), default=4)
            if not group_link.keep_candidate(False, True, per_f, required_count=min(4, req)):
                del clip["tracks"][before_len:]
                return []
    return extra


def stage_window(clip_root: Path, cache_root: Path, pin: str, project: str, plan: dict,
                 cursor: str, window: int = 32, model=None, augment_fn=None,
                 tile_crowds: bool = False, yield_fn=None):
    """Run Pass-A detection/grounding/tiling across upcoming window before Pass-B 7B voting."""
    if cache_root is None or not pin or plan.get("recommended") != "vote":
        return dict(staged=0, cached=0)
    if __package__:
        from . import scene_search as search
    else:
        import scene_search as search

    augment_fn = search.augment if augment_fn is None else augment_fn
    uids_res, vids_res, held_res = search.reserved(Path(clip_root))
    open_lbls = open_vocab_labels(plan)
    want_tiles = bool(tile_crowds and is_crowd_plan(plan))

    with closing(sqlite3.connect((Path(clip_root) / "clips.db").resolve().as_uri() + "?mode=ro", uri=True, timeout=2)) as cdb:
        cdb.row_factory = sqlite3.Row
        ranked = clip_sq8.read_ranked_page(cdb, cache_root, pin, project, plan, cursor, window, uids_res, Counter())
        if ranked is not None:
            rows = ranked[0]
        else:
            rows = list(search._read(cdb, project, cursor, window))[:window]

    todo = []
    cached = 0
    rdb = _open_db(cache_root, write=False)
    try:
        for r in rows:
            if not r["payload"] or r["id"] in uids_res or search.digest(r["video"]) in vids_res:
                continue
            need_raw = not r["evidence"] or not r["confirmed"]
            if not need_raw and not open_lbls and not want_tiles:
                continue
            k = _stage_key(r["id"], r["src_hash"], pin, plan, tile_crowds=want_tiles)
            if rdb is not None and rdb.execute("SELECT 1 FROM staged_clips WHERE k=?", (k,)).fetchone():
                cached += 1
                continue
            todo.append((r, k, need_raw))
    finally:
        if rdb is not None:
            rdb.close()

    if not todo:
        return dict(staged=0, cached=cached)

    from contextlib import contextmanager

    @contextmanager
    def _clip_model():
        if model is not None:
            yield model
            return
        if __package__:
            from .scene_adapter import bound_models
        else:
            from scene_adapter import bound_models
        bump = any("speed_bump" in b.get("targets", ()) + b.get("exclude", ()) for b in plan["branches"])
        with bound_models("hybrid", bump=bump) as bound:
            yield bound

    staged = 0
    counts = Counter()
    with closing(_open_db(cache_root, write=True)) as wdb:
        for r, k, need_raw in todo:
            if yield_fn and not yield_fn():
                break
            with _clip_model() as bound:
                if need_raw:
                    clip = raw.build(r, plan, bound, held_res, counts)
                    if clip is None:
                        continue
                    if open_lbls and any(language._common(clip, b, set()) for b in plan["branches"]):
                        augment_fn(clip, open_lbls, bound, counts)
                    if want_tiles and any(language._common(clip, b, set()) for b in plan["branches"]):
                        _apply_crowd_tiling(clip, plan, bound)
                    blob = _serialize_clip(clip)
                else:
                    clip = mining._record(r)
                    if any(f.get("source_sha256") in held_res for f in clip["frames"]):
                        continue
                    start_n = len(clip["tracks"])
                    if open_lbls and any(language._common(clip, b, set()) for b in plan["branches"]):
                        augment_fn(clip, open_lbls, bound, counts)
                    if want_tiles and any(language._common(clip, b, set()) for b in plan["branches"]):
                        _apply_crowd_tiling(clip, plan, bound)
                    extra = clip["tracks"][start_n:]
                    blob = _serialize_clip(clip, extra_tracks=extra)
            with wdb:
                wdb.execute(
                    "INSERT OR REPLACE INTO staged_clips VALUES(?,?,?,?,?)",
                    (k, r["id"], r["src_hash"], blob, time.time()),
                )
            staged += 1
        with wdb:
            wdb.execute("DELETE FROM staged_clips WHERE updated < ?", (time.time() - 7 * 86400,))
    return dict(staged=staged, cached=cached, counts=dict(counts))
