"""Global Clip SQ8 keyframe vector index & monotonic two-phase Top-K coarse recall.

Stores 2 keyframes (1/3 and 2/3) per clip in symmetric int8 SQ8 (~2.3 KB/clip) inside
local ext4 vector_cache/clip_sq8.sqlite. Never writes to clips.db or network shares.
"""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import time
import zlib

import numpy as np
from PIL import Image

if __package__:
    from . import clip_evidence as ce, scene_language as language, scene_mining as mining
else:
    import clip_evidence as ce, scene_language as language, scene_mining as mining

CURSOR_PREFIX = "!sq8:"
DB_NAME = "clip_sq8.sqlite"

# Canonical English SigLIP prompt bank pre-encoded per model pin so online vote/evidence
# workers rank 86k+ clips on CPU with zero GPU model-switch cooldown.
OBJECT_PROMPTS = {
    "person": "pedestrians or people on or near the street",
    "car": "passenger cars driving on the road",
    "truck": "a large cargo truck or heavy commercial vehicle on the road",
    "bus": "a public transit bus or coach on the road",
    "motorcycle": "motorcycles or motorbikes on the street",
    "bicycle": "bicycles or cyclists on the street",
    "rider": "two-wheeler riders on motorcycles, scooters, or bicycles",
    "vehicle": "motor vehicles on the roadway",
    "electric scooter": "electric scooters or e-bikes on the street",
    "traffic cone": "orange traffic cones placed on the road",
    "water filled road barrier": "plastic water-filled road barriers on the street",
    "bollard": "roadside bollards or posts",
    "road debris": "fallen debris, boxes, or obstacles lying on the road surface",
    "speed_bump": "a speed bump across the road surface",
    "forklift": "a forklift operating near the road",
    "excavator": "an excavator or construction machine on the road",
    "crosswalk": "a painted pedestrian zebra crosswalk on the street",
    "traffic light": "traffic signal lights at an intersection",
    "road construction": "a road construction work zone with barriers and signs",
    "construction vehicle": "a yellow construction vehicle or road work truck",
    "dog": "a dog on or near the street",
    "cat": "a cat near the road",
    "cow": "cattle or cows on the road",
    "horse": "a horse near the road",
    "train": "a train or railway crossing",
}

SEMANTIC_PROMPT_BANK = (
    (r"打伞|撑伞", "a pedestrian holding an open umbrella on the street"),
    (r"积水|反光|湿滑", "standing water puddles or wet specular reflections on the road surface"),
    (r"集中|聚集|一起|扎堆|人群|多人|成群", "a dense crowd of many people gathered closely together on the street"),
    (r"过马路|横穿|穿马路", "a pedestrian walking across the vehicle roadway or crosswalk"),
    (r"道路拥堵|拥堵|堵车|排队", "heavy traffic congestion with many queued cars filling the lanes ahead"),
    (r"变道|加塞|切入|并线|抢行", "a vehicle cutting in closely or changing lanes into the front driving lane"),
    (r"鬼探头|冲出|窜出|车缝", "a pedestrian suddenly emerging from behind a parked or occluding vehicle"),
    (r"急刹|急停|刹车灯|双闪", "a vehicle ahead braking hard with bright red rear brake lights illuminated"),
    (r"停着|停放|违停|临停", "vehicles or motorcycles parked stationary along the roadside curb"),
    (r"逆行", "a vehicle or rider moving wrong-way against oncoming traffic"),
    (r"摔倒|倒地", "a person or rider fallen down on the road surface"),
    (r"施工|改道|封路", "a road construction zone with cones, barriers, and lane closure"),
)

ENV_PROMPTS = {
    ("time", "夜晚"): "a night-time dashcam street scene in the dark with headlights",
    ("time", "白天"): "a daytime dashcam road scene",
    ("weather", "雨天"): "a rainy dashcam road scene with wet pavement",
    ("weather", "雪天"): "a snowy dashcam road scene with snow on the ground",
    ("weather", "雾天"): "a foggy low-visibility dashcam road scene",
    ("scene", "隧道"): "driving inside an underground road tunnel",
    ("scene", "高速公路"): "driving on a multi-lane expressway or highway",
    ("scene", "施工区域"): "a road construction work zone",
    ("junction", "十字路口"): "an urban four-way street intersection",
    ("junction", "路口"): "a road intersection or junction",
    ("road_surface", "湿滑路面"): "wet reflective asphalt road surface after rain",
}


def all_canonical_prompts():
    out = []
    for p in OBJECT_PROMPTS.values():
        out.append("a dashcam view of " + p)
    for _, p in SEMANTIC_PROMPT_BANK:
        out.append("a dashcam view of " + p)
    for p in ENV_PROMPTS.values():
        out.append(p)
    for _, g in language.SEMANTIC_GLOSS:
        out.append(g.split(" (")[0])
    return list(dict.fromkeys(out))


def prompts_for_plan(plan):
    q = plan.get("query", "")
    prompts = []
    for pat, p in SEMANTIC_PROMPT_BANK:
        if re.search(pat, q):
            prompts.append("a dashcam view of " + p)
    for b in plan.get("branches", ()):
        for t in b.get("targets", ()):
            if t in OBJECT_PROMPTS:
                prompts.append("a dashcam view of " + OBJECT_PROMPTS[t])
        for field, val in (b.get("tags") or {}).items():
            ep = ENV_PROMPTS.get((field, val))
            if ep:
                prompts.append(ep)
    for pat, g in language.SEMANTIC_GLOSS:
        if re.search(pat, q):
            prompts.append(g.split(" (")[0])
    return list(dict.fromkeys(prompts))[:4]


def encode_sq8(vec):
    v = np.asarray(vec, dtype=np.float32).ravel()
    if v.ndim != 1 or len(v) < 2 or not np.isfinite(v).all():
        raise ValueError("invalid embedding vector")
    norm = float(np.linalg.norm(v))
    if norm <= 1e-8:
        raise ValueError("zero embedding norm")
    v = v / norm
    peak = float(np.abs(v).max())
    q = np.rint(v * (127.0 / max(peak, 1e-8))).clip(-127, 127).astype(np.int8)
    return b"S" + q.tobytes()


def decode_sq8(blob):
    if not isinstance(blob, (bytes, bytearray, memoryview)) or len(blob) < 3 or bytes(blob[:1]) != b"S":
        raise ValueError("invalid SQ8 blob")
    arr = np.frombuffer(memoryview(blob)[1:], dtype=np.int8).astype(np.float32)
    norm = float(np.linalg.norm(arr))
    if norm <= 1e-8:
        raise ValueError("zero SQ8 norm")
    return arr / norm


def decode_sq8_matrix(blobs, dim):
    n = len(blobs)
    mat = np.empty((n, dim), dtype=np.float32)
    for i, b in enumerate(blobs):
        if len(b) != dim + 1 or b[:1] != b"S":
            raise ValueError("corrupt SQ8 row")
        row = np.frombuffer(memoryview(b)[1:], dtype=np.int8).astype(np.float32)
        norm = float(np.linalg.norm(row))
        mat[i] = row / max(norm, 1e-8)
    return mat


def _open_db(cache_root: Path, write=False):
    if write:
        cache_root.mkdir(parents=True, exist_ok=True)
    dbpath = cache_root / DB_NAME
    if dbpath.is_symlink():
        raise ValueError("unsafe SQ8 index path")
    if not write and not dbpath.is_file():
        return None
    uri = dbpath.as_uri() + ("?mode=rwc" if write else "?mode=ro")
    db = sqlite3.connect(uri, uri=True, timeout=8)
    if write:
        db.executescript("""
            PRAGMA journal_mode=WAL;
            PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS clip_vectors(
                project TEXT NOT NULL,
                uid TEXT NOT NULL,
                src_hash TEXT NOT NULL,
                pin TEXT NOT NULL,
                sha1 TEXT NOT NULL,
                v1 BLOB NOT NULL,
                sha2 TEXT NOT NULL,
                v2 BLOB NOT NULL,
                updated REAL NOT NULL,
                PRIMARY KEY(project, uid)
            );
            CREATE INDEX IF NOT EXISTS idx_clip_vec_proj ON clip_vectors(project, pin);
            CREATE TABLE IF NOT EXISTS text_vectors(
                pin TEXT NOT NULL,
                prompt TEXT NOT NULL,
                vec BLOB NOT NULL,
                PRIMARY KEY(pin, prompt)
            );
            CREATE TABLE IF NOT EXISTS rank_snapshots(
                token TEXT PRIMARY KEY,
                project TEXT NOT NULL,
                created REAL NOT NULL,
                uids_zlib BLOB NOT NULL
            );
        """)
    return db


def sample_frame_pair(clip):
    readable = [f for f in clip.get("frames", ()) if f.get("readable") and f.get("source_sha256")]
    if len(readable) < 2:
        return None
    return readable[len(readable) // 3], readable[(2 * len(readable)) // 3]


def index_project(clip_root: Path, cache_root: Path, pin: str, project: str, model,
                  read_fn=None, max_clips=512, yield_fn=None, extra_prompts=()):
    """Incrementally encode canonical text prompts + unindexed clip keyframes in SQ8."""
    read_fn = ce.read_matching_frame if read_fn is None else read_fn
    prompts = list(dict.fromkeys(all_canonical_prompts() + list(extra_prompts)))
    encoded_texts = 0
    encoded_clips = 0
    reused_clips = 0

    with closing(_open_db(cache_root, write=True)) as vdb:
        existing_texts = {
            r[0] for r in vdb.execute("SELECT prompt FROM text_vectors WHERE pin=?", (pin,))
        }
        missing_texts = [p for p in prompts if p not in existing_texts]
        def _call_texts(batch_p):
            if callable(model) and not hasattr(model, "texts"):
                with model() as m:
                    return m.texts(batch_p)
            return model.texts(batch_p)

        def _call_vectors(ims):
            if callable(model) and not hasattr(model, "vectors"):
                with model() as m:
                    return m.vectors(ims)
            return model.vectors(ims)

        for i in range(0, len(missing_texts), 8):
            if yield_fn and not yield_fn():
                return dict(encoded_texts=encoded_texts, encoded_clips=encoded_clips,
                            reused_clips=reused_clips, yielded=True)
            batch_p = missing_texts[i:i + 8]
            vecs = np.asarray(_call_texts(batch_p), dtype=np.float32)
            if vecs.ndim != 2 or len(vecs) != len(batch_p) or not np.isfinite(vecs).all():
                raise ValueError("invalid text vectors")
            norms = np.linalg.norm(vecs, axis=1, keepdims=True)
            vecs = vecs / np.maximum(norms, 1e-8)
            with vdb:
                for p, v in zip(batch_p, vecs):
                    vdb.execute("INSERT OR REPLACE INTO text_vectors VALUES(?,?,?)", (pin, p, v.tobytes()))
                    encoded_texts += 1

        have_clips = {
            r[0]: r[1]
            for r in vdb.execute("SELECT uid, src_hash FROM clip_vectors WHERE project=? AND pin=?", (project, pin))
        }

        todo = []
        with closing(sqlite3.connect((Path(clip_root) / "clips.db").resolve().as_uri() + "?mode=ro", uri=True)) as cdb:
            cdb.row_factory = sqlite3.Row
            sql = """SELECT c.id, c.project, c.src_hash, c.video, e.evidence, e.context, e.policy, e.confirmed, d.payload
                     FROM clips c LEFT JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
                     LEFT JOIN detail d ON c.id=d.id
                     WHERE c.active=1 AND c.project=? ORDER BY c.id"""
            for r in cdb.execute(sql, (project,)):
                if have_clips.get(r["id"]) == r["src_hash"]:
                    reused_clips += 1
                    continue
                if not r["payload"]:
                    continue
                try:
                    if r["evidence"] and r["confirmed"]:
                        c = mining._record(r)
                    else:
                        item = mining._unpack(r["payload"])
                        paths = item.get("frame_paths") or []
                        if len(paths) < 2:
                            continue
                        i1, i2 = len(paths) // 3, (2 * len(paths)) // 3
                        pair_frames = []
                        for p in (paths[i1], paths[i2]):
                            raw_bytes = Path(p).read_bytes()
                            pair_frames.append(dict(
                                path=p,
                                readable=True,
                                source_sha256=hashlib.sha256(raw_bytes).hexdigest(),
                                source_version=ce.frame_version(p),
                            ))
                        c = dict(uid=r["id"], source_hash=r["src_hash"], frames=pair_frames)
                    pair = sample_frame_pair(c)
                    if pair is not None:
                        todo.append((r["id"], r["src_hash"], pair[0], pair[1]))
                        if len(todo) >= max_clips:
                            break
                except Exception:
                    continue

        for i in range(0, len(todo), 4):
            if yield_fn and not yield_fn():
                return dict(encoded_texts=encoded_texts, encoded_clips=encoded_clips,
                            reused_clips=reused_clips, yielded=True)
            batch = todo[i:i + 4]
            ims = []
            valid_batch = []
            for uid, sh, f1, f2 in batch:
                try:
                    im1 = Image.fromarray(read_fn(f1)[:, :, ::-1]).resize((384, 384))
                    im2 = Image.fromarray(read_fn(f2)[:, :, ::-1]).resize((384, 384))
                    ims.extend((im1, im2))
                    valid_batch.append((uid, sh, f1["source_sha256"], f2["source_sha256"]))
                except Exception:
                    continue
            if not valid_batch:
                continue
            vecs = np.asarray(_call_vectors(ims), dtype=np.float32)
            if vecs.ndim != 2 or len(vecs) != 2 * len(valid_batch) or not np.isfinite(vecs).all():
                raise ValueError("invalid image vectors")
            now = time.time()
            with vdb:
                for j, (uid, sh, sha1, sha2) in enumerate(valid_batch):
                    b1 = encode_sq8(vecs[2 * j])
                    b2 = encode_sq8(vecs[2 * j + 1])
                    vdb.execute(
                        "INSERT OR REPLACE INTO clip_vectors VALUES(?,?,?,?,?,?,?,?,?)",
                        (project, uid, sh, pin, sha1, b1, sha2, b2, now),
                    )
                    encoded_clips += 1
    return dict(encoded_texts=encoded_texts, encoded_clips=encoded_clips,
                reused_clips=reused_clips, yielded=False)


def parse_cursor(cursor: str):
    if not cursor or not cursor.startswith(CURSOR_PREFIX):
        return None
    body = cursor[len(CURSOR_PREFIX):]
    parts = body.split(":", 2)
    if len(parts) < 2 or not re.fullmatch(r"[0-9a-f]{16}", parts[0]):
        raise ValueError("无效的 SQ8 检索游标")
    token = parts[0]
    if parts[1] == "~seq":
        seq_cursor = parts[2] if len(parts) == 3 else ""
        return dict(token=token, phase="seq", seq_cursor=seq_cursor)
    if len(parts) != 2 or not re.fullmatch(r"\d{12}", parts[1]):
        raise ValueError("无效的 SQ8 步进游标")
    return dict(token=token, phase="rank", offset=int(parts[1]))


def _create_snapshot(cache_root: Path, pin: str, project: str, plan: dict, held_uids: set):
    vdb = _open_db(cache_root, write=False)
    if vdb is None:
        return None
    try:
        prompts = prompts_for_plan(plan)
        if not prompts:
            return None
        t_rows = []
        for p in prompts:
            row = vdb.execute("SELECT vec FROM text_vectors WHERE pin=? AND prompt=?", (pin, p)).fetchone()
            if row:
                arr = np.frombuffer(row[0], dtype=np.float32)
                if len(arr) >= 2 and np.isfinite(arr).all():
                    t_rows.append(arr / max(float(np.linalg.norm(arr)), 1e-8))
        if not t_rows:
            return None
        dim = len(t_rows[0])
        if any(len(t) != dim for t in t_rows):
            return None
        t_mat = np.stack(t_rows, axis=1)  # (D, P)

        rows = vdb.execute(
            "SELECT uid, v1, v2 FROM clip_vectors WHERE project=? AND pin=? ORDER BY uid",
            (project, pin),
        ).fetchall()
        rows = [r for r in rows if r[0] not in held_uids and len(r[1]) == dim + 1 and len(r[2]) == dim + 1]
        if len(rows) < 8:
            return None
        uids = [r[0] for r in rows]
        m1 = decode_sq8_matrix([r[1] for r in rows], dim)
        m2 = decode_sq8_matrix([r[2] for r in rows], dim)
        s1 = (m1 @ t_mat).max(axis=1)
        s2 = (m2 @ t_mat).max(axis=1)
        scores = np.maximum(s1, s2)
        # Stable descending similarity order across all indexed clips
        order_idx = sorted(range(len(uids)), key=lambda i: (-float(scores[i]), uids[i]))
        ranked_uids = [uids[i] for i in order_idx]
    finally:
        vdb.close()

    token = hashlib.sha256(
        json.dumps([pin, project, plan["plan_id"], ranked_uids[:32], len(ranked_uids)]).encode()
    ).hexdigest()[:16]
    compressed = zlib.compress(json.dumps(ranked_uids).encode("utf-8"), level=6)
    with closing(_open_db(cache_root, write=True)) as wdb:
        with wdb:
            wdb.execute(
                "INSERT OR REPLACE INTO rank_snapshots VALUES(?,?,?,?)",
                (token, project, time.time(), compressed),
            )
            # Prune snapshots older than 7 days
            wdb.execute("DELETE FROM rank_snapshots WHERE created < ?", (time.time() - 7 * 86400,))
    return token, ranked_uids


def _load_snapshot(cache_root: Path, token: str, project: str):
    vdb = _open_db(cache_root, write=False)
    if vdb is None:
        raise ValueError("SQ8 索引快照不存在")
    try:
        row = vdb.execute("SELECT project, uids_zlib FROM rank_snapshots WHERE token=?", (token,)).fetchone()
        if not row or row[0] != project:
            raise ValueError("SQ8 检索快照已过期，请重新开始任务")
        return json.loads(zlib.decompress(row[1]).decode("utf-8"))
    finally:
        vdb.close()


def read_ranked_page(cdb, cache_root: Path, pin: str, project: str, plan: dict,
                     cursor: str, limit: int, held_uids: set, counts):
    """Return (rows, next_cursors_per_consumed_row, has_more) or None if SQ8 is unavailable."""
    if not pin or cache_root is None:
        return None
    state = parse_cursor(cursor)
    if state is None:
        if cursor:
            # Existing mid-scan sequential job keeps legacy sequential cursor
            return None
        created = _create_snapshot(cache_root, pin, project, plan, held_uids)
        if created is None:
            return None
        token, ranked_uids = created
        state = dict(token=token, phase="rank", offset=0)
    else:
        token = state["token"]
        ranked_uids = _load_snapshot(cache_root, token, project)

    ranked_set = set(ranked_uids)
    out_rows = []
    out_cursors = []

    if state["phase"] == "rank":
        offset = state["offset"]
        by_id_sql = """SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
                       FROM clips c LEFT JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
                       LEFT JOIN detail d ON c.id=d.id
                       WHERE c.active=1 AND c.project=? AND c.id=?"""
        pos = offset
        while pos < len(ranked_uids) and len(out_rows) < limit + 1:
            uid = ranked_uids[pos]
            pos += 1
            r = cdb.execute(by_id_sql, (project, uid)).fetchone()
            if r is not None:
                out_rows.append(r)
                next_cur = (
                    f"{CURSOR_PREFIX}{token}:{pos:012d}"
                    if pos < len(ranked_uids)
                    else f"{CURSOR_PREFIX}{token}:~seq:"
                )
                out_cursors.append(next_cur)
                if len(out_rows) <= limit:
                    counts["sq8_ranked"] += 1
        if len(out_rows) >= limit + 1:
            return out_rows[:limit], out_cursors[:limit], True
        # Top-K ranked pool exhausted inside this batch -> seamlessly append sequential unindexed remainder
        seq_cursor = ""
    else:
        seq_cursor = state["seq_cursor"]

    seq_sql = """SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
                 FROM clips c LEFT JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
                 LEFT JOIN detail d ON c.id=d.id
                 WHERE c.active=1 AND c.project=? AND c.id>? ORDER BY c.id LIMIT ?"""
    curr = seq_cursor
    while len(out_rows) < limit + 1:
        batch = cdb.execute(seq_sql, (project, curr, max(64, (limit + 1 - len(out_rows)) * 2))).fetchall()
        if not batch:
            break
        for r in batch:
            curr = r["id"]
            if curr in ranked_set:
                continue
            out_rows.append(r)
            out_cursors.append(f"{CURSOR_PREFIX}{token}:~seq:{curr}")
            if len(out_rows) >= limit + 1:
                break

    has_more = len(out_rows) > limit
    if has_more:
        out_rows = out_rows[:limit]
        out_cursors = out_cursors[:limit]
    elif out_cursors:
        # Check if any unvisited sequential rows remain when phase transitions right on boundary
        last_cur = out_cursors[-1]
        if last_cur.endswith(":~seq:"):
            rem = cdb.execute(seq_sql, (project, "", 32)).fetchall()
            has_unindexed = any(r["id"] not in ranked_set for r in rem)
            if not has_unindexed:
                out_cursors[-1] = ""
            else:
                has_more = True
        else:
            out_cursors[-1] = ""
    return out_rows, out_cursors, has_more


def lookup_clip_vector(cache_root: Path, project: str, uid: str, pin: str = ""):
    """Fetch mean L2-normalized keyframe embedding for diversity / feedback suppression."""
    if cache_root is None:
        return None
    vdb = _open_db(cache_root, write=False)
    if vdb is None:
        return None
    try:
        if pin:
            row = vdb.execute("SELECT v1, v2 FROM clip_vectors WHERE project=? AND uid=? AND pin=?", (project, uid, pin)).fetchone()
        else:
            row = vdb.execute("SELECT v1, v2 FROM clip_vectors WHERE project=? AND uid=? ORDER BY updated DESC LIMIT 1", (project, uid)).fetchone()
        if not row:
            return None
        v = decode_sq8(row[0]) + decode_sq8(row[1])
        n = float(np.linalg.norm(v))
        return (v / n) if n > 1e-8 else None
    except Exception:
        return None
    finally:
        vdb.close()
