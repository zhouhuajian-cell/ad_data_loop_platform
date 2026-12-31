"""Local Clip read model. Legacy project stores are always read-only."""

import os, sys, json, sqlite3, time, hashlib, zlib, subprocess, math, threading
from pathlib import Path
from contextlib import contextmanager, closing
if __package__:
    from . import clip_evidence as quality
else:
    import clip_evidence as quality

ROOT = Path(os.environ.get("CLIP_FLOW_DIR", "/data/avsynth/state/clip_flow"))
CLIP_PAGE_SIZE = 15
SOURCE = Path("/opt/ad_mining/index_store")
_DATA_KIND_CACHE = {}


def data_kind(source):
    """Classify a Clip source as GT (annotated), Lidar (unlabelled radar), or Image."""
    source = source or {}
    if source.get("sensor_kind") in ("GT", "Lidar", "Image"):
        return source["sensor_kind"]
    if source.get("annotation_paths") or source.get("annotations") or source.get("label_paths"):
        return "GT"
    root = source.get("sensor_root")
    if root:
        cached = _DATA_KIND_CACHE.get(str(root))
        if cached:
            return cached
        kind = "Image"
        has_lidar = False
        try:
            with os.scandir(root) as entries:
                for entry in entries:
                    low = entry.name.lower()
                    if entry.is_file() and low.endswith((".xml", ".json", ".label")):
                        kind = "GT"
                        break
                    if not entry.is_dir():
                        continue
                    if low.startswith(("label", "annotation")) or low in ("labels", "annotations"):
                        try:
                            with os.scandir(entry.path) as labels:
                                if any(f.name.lower().endswith((".xml", ".json", ".label")) for f in labels):
                                    kind = "GT"
                                    break
                        except OSError:
                            pass
                    if "lidar" in low or "radar" in low:
                        has_lidar = True
        except OSError:
            pass
        if kind != "GT" and has_lidar:
            kind = "Lidar"
        if kind == "Image" and source.get("native_sensor"):
            # Legacy native-sensor clips were validated with XML annotations at intake.
            kind = "GT"
        _DATA_KIND_CACHE[str(root)] = kind
        return kind
    return "GT" if source.get("native_sensor") else "Image"
DIMS = (
    "time",
    "weather",
    "scene",
    "road_shape",
    "road_surface",
    "junction",
    "lighting",
    "lane_count",
    "traffic_state",
    "traffic_sign",
    "events",
    "objects",
    "static_obstacles",
)
MODEL = "Qwen/Qwen2-VL-7B-Instruct"


DIM_GROUPS = {
    "time": ["time"],
    "weather": ["weather"],
    "scene": ["scene"],
    "objects": ["objects"],
    "events": ["events"],
    "traffic_sign": ["traffic_sign"],
    "road_shape": ["road_shape"],
    "road_surface": ["road_surface"],
    "junction": ["junction"],
    "static_obstacles": ["static_obstacles"],
}

STATIC_OBSTACLE_LABELS = {
    "锥桶", "交通锥", "雪糕筒", "水马", "路桩", "防撞桶", "隔离墩",
    "施工围挡", "警示柱", "护栏", "停车挡车器", "路障",
    "施工牌", "路侧固定设施", "静态障碍物", "cone", "traffic cone",
    "barrier", "water barrier", "bollard", "roadblock",
}

# Open-vocabulary labels are kept, with a lightweight canonical alias layer.
LABEL_ALIASES = {
    "小汽车": "小车", "小客车": "小车", "轿车": "小车",
    "晴朗": "晴天", "晴": "晴天",
    "十字交叉口": "十字路口", "行人横过道路": "行人横穿",
    "行人进入车道": "行人横穿", "行人离开车道": "行人横穿",
    "非机动车进入车道": "非机动车横穿", "非机动车离开车道": "非机动车横穿",
    "电瓶车": "两轮车", "自行车": "两轮车", "摩托车": "两轮车",
}


def canonical_label(v):
    return LABEL_ALIASES.get(str(v), str(v))


@contextmanager
def db():
    ROOT.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(str(ROOT / "clips.db"), timeout=8)) as c:
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        with c:
            yield c


def init():
    with db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS clips(
          id TEXT PRIMARY KEY, project TEXT, name TEXT, video TEXT, start REAL, end REAL,
          n INT, status TEXT, judged INT, tags TEXT, active INT, src_hash TEXT);
        CREATE INDEX IF NOT EXISTS listing ON clips(project,active,status,id);
        CREATE INDEX IF NOT EXISTS by_project ON clips(project,active,id);
        CREATE TABLE IF NOT EXISTS detail(id TEXT PRIMARY KEY, payload BLOB);
        CREATE TABLE IF NOT EXISTS facet(id TEXT,project TEXT,dim TEXT,val TEXT,PRIMARY KEY(id,dim,val)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS counts ON facet(project,dim,val,id);
        CREATE TABLE IF NOT EXISTS snapshots(project TEXT PRIMARY KEY,stamp TEXT,updated REAL);
        CREATE TABLE IF NOT EXISTS deleted_projects(project TEXT PRIMARY KEY,deleted_at REAL);
        CREATE TABLE IF NOT EXISTS history(id TEXT,at REAL,action TEXT,note TEXT);
        CREATE INDEX IF NOT EXISTS trace ON history(id,at);
        CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY,state TEXT,at REAL,error TEXT);
        CREATE TABLE IF NOT EXISTS results(id TEXT PRIMARY KEY,at REAL,result TEXT);
        CREATE TABLE IF NOT EXISTS clip_label_settings(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE IF NOT EXISTS evidence_records(id TEXT PRIMARY KEY,policy TEXT,source_hash TEXT,confirmed TEXT,pending TEXT,evidence BLOB,context BLOB,updated REAL);
        CREATE TABLE IF NOT EXISTS clip_quality(id TEXT,dim TEXT,state TEXT,version TEXT,src TEXT,updated REAL,payload TEXT,PRIMARY KEY(id,dim)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS quality_counts ON clip_quality(dim,state,id);
        CREATE TABLE IF NOT EXISTS source_remaps(id TEXT PRIMARY KEY,source_hash TEXT,original_video TEXT,resolved_video TEXT,mapping BLOB,updated REAL);
        CREATE TABLE IF NOT EXISTS source_recovery_attempts(id TEXT PRIMARY KEY,source_hash TEXT,error TEXT,updated REAL);
        CREATE TABLE IF NOT EXISTS evidence_versions(id TEXT,revision TEXT,policy TEXT,source_hash TEXT,confirmed TEXT,pending TEXT,evidence BLOB,context BLOB,updated REAL,PRIMARY KEY(id,revision));
        CREATE TABLE IF NOT EXISTS verified_facet(id TEXT,project TEXT,dim TEXT,val TEXT,PRIMARY KEY(id,dim,val)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS verified_counts ON verified_facet(project,dim,val,id);
        CREATE TABLE IF NOT EXISTS weak_facet(id TEXT,project TEXT,dim TEXT,val TEXT,src TEXT,PRIMARY KEY(id,dim,val)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS weak_counts ON weak_facet(project,dim,val,id);
        CREATE TABLE IF NOT EXISTS none_facet(id TEXT,project TEXT,dim TEXT,val TEXT,src TEXT,PRIMARY KEY(id,dim,val)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS none_counts ON none_facet(project,dim,val,id);
        CREATE VIEW IF NOT EXISTS accepted_facet AS
          SELECT id,project,dim,val FROM verified_facet
          UNION ALL
          SELECT w.id,w.project,w.dim,w.val FROM weak_facet w JOIN clips c USING(id)
          JOIN evidence_records e USING(id) WHERE c.active=1 AND c.src_hash=w.src
          AND e.source_hash=w.src AND e.context IS NOT NULL
          UNION ALL
          SELECT w.id,w.project,w.dim,w.val FROM none_facet w JOIN clips c USING(id)
          JOIN evidence_records e USING(id) WHERE c.active=1 AND c.src_hash=w.src
          AND e.source_hash=w.src AND e.context IS NOT NULL;
        CREATE TABLE IF NOT EXISTS review_facet(id TEXT,project TEXT,dim TEXT,val TEXT,PRIMARY KEY(id,dim,val)) WITHOUT ROWID;
        CREATE INDEX IF NOT EXISTS review_counts ON review_facet(project,dim,val,id);
        CREATE TABLE IF NOT EXISTS clip_refresh(id TEXT PRIMARY KEY,src TEXT NOT NULL,version TEXT NOT NULL,staged BLOB,completed REAL,old_tags TEXT,old_revision TEXT,new_revision TEXT);
        CREATE TABLE IF NOT EXISTS clip_tag_versions(id TEXT,revision TEXT,src TEXT,tags TEXT,updated REAL,PRIMARY KEY(id,revision));
        CREATE TABLE IF NOT EXISTS evidence_queue(id TEXT PRIMARY KEY,priority INT,state TEXT,context_state TEXT,updated REAL,error TEXT);
        CREATE INDEX IF NOT EXISTS evidence_queue_order ON evidence_queue(state,priority,updated);
        CREATE INDEX IF NOT EXISTS evidence_context_order ON evidence_queue(context_state,priority,updated);
        CREATE TABLE IF NOT EXISTS clip_task_controls(project TEXT PRIMARY KEY,paused INT DEFAULT 0,updated REAL);
        CREATE TABLE IF NOT EXISTS intake(id TEXT PRIMARY KEY,project TEXT,root TEXT,state TEXT,created REAL,updated REAL,error TEXT);
        CREATE TABLE IF NOT EXISTS sim_links(clip_uid TEXT,job TEXT,module TEXT,status TEXT,pool_id TEXT,updated REAL,PRIMARY KEY(clip_uid,job));
        CREATE TABLE IF NOT EXISTS production_refs(job TEXT PRIMARY KEY,stage TEXT,module TEXT,state TEXT,source TEXT,project TEXT,frames INT,updated REAL,manifest TEXT);
        CREATE TABLE IF NOT EXISTS intake_progress(id TEXT PRIMARY KEY,files INT,frames INT,current TEXT,updated REAL);
        CREATE TABLE IF NOT EXISTS delivery_queue(id TEXT PRIMARY KEY,state TEXT,created REAL,updated REAL,target TEXT,mode TEXT,items TEXT,results TEXT,error TEXT);
        """)
        intake_cols = [r[1] for r in c.execute("PRAGMA table_info(intake)")]
        for col, ddl in (("step", "INT DEFAULT 1"), ("event_window", "INT DEFAULT 0"),
                         ("sample_every", "INT DEFAULT 10"), ("window_seconds", "REAL DEFAULT 15"),
                         ("window_stride", "REAL DEFAULT 7.5")):
            if col not in intake_cols:
                c.execute("ALTER TABLE intake ADD COLUMN " + col + " " + ddl)


def pack(x):
    return zlib.compress(
        json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode(), 1
    )


def tags_of(item):
    vlm = item.get("vlm_result") or {}
    scene = vlm.get("scene") or {}
    result = {}
    for dim in DIMS:
        for src in (item.get("final_tags"), item.get("human_tags"), scene, vlm):
            if not isinstance(src, dict) or not src.get(dim):
                continue
            values = src[dim]
            if isinstance(values, dict):
                values = [k for k, v in values.items() if v]
            tags = []
            for v in values if isinstance(values, list) else [values]:
                if isinstance(v, dict):
                    v = (
                        v.get("type")
                        or v.get("name")
                        or v.get("event_type")
                        or v.get("class")
                    )
                if (
                    isinstance(v, str)
                    and v.lower() not in ("unknown", "none", "未知", "")
                    and len(v) <= 64
                ):
                    tags.append(v)
            if tags:
                result[dim] = list(dict.fromkeys(tags))
                break
    if result.get("objects"):
        moved = [v for v in result["objects"] if v in STATIC_OBSTACLE_LABELS]
        if moved:
            result["static_obstacles"] = list(dict.fromkeys(result.get("static_obstacles", []) + moved))
            result["objects"] = [v for v in result["objects"] if v not in STATIC_OBSTACLE_LABELS]
    return result


def index_tags(c, uid, project, tags):
    c.execute("DELETE FROM facet WHERE id=?", (uid,))
    c.executemany(
        "INSERT INTO facet VALUES(?,?,?,?)",
        ((uid, project, k, v) for k, vals in tags.items() for v in vals),
    )


def stamp(path):
    import source_frames
    st = source_frames.stat(path)
    return f"{st.st_size}-{st.st_mtime_ns}"


def canonical_labels_enabled(c):
    return bool(c.execute("SELECT 1 FROM clip_label_settings WHERE key='canonical' AND value='1'").fetchone())


def publish_verified(c,uid,project,confirmed):
    if canonical_labels_enabled(c):return
    labels={dim:list(values) for dim,values in confirmed.items() if dim in DIM_GROUPS}
    c.execute("UPDATE clips SET tags=? WHERE id=?",(json.dumps(labels,ensure_ascii=False),uid))
    index_tags(c,uid,project,labels)


def activate_canonical_labels():
    """Replace the production label index with current verified evidence."""
    init()
    with db() as c:
        # The DB contract also covers already-running worker processes and
        # any future callers that update the evidence table directly.
        c.executescript("""
        BEGIN IMMEDIATE;
        INSERT OR REPLACE INTO clip_label_settings VALUES('canonical','1');
        CREATE TRIGGER IF NOT EXISTS publish_evidence_insert AFTER INSERT ON evidence_records
        WHEN NEW.policy='clip-evidence-v2' AND EXISTS(SELECT 1 FROM clip_label_settings WHERE key='canonical' AND value='1')
        AND EXISTS(SELECT 1 FROM clips WHERE id=NEW.id AND src_hash=NEW.source_hash)
        BEGIN
          UPDATE clips SET tags=NEW.confirmed WHERE id=NEW.id AND src_hash=NEW.source_hash;
          DELETE FROM facet WHERE id=NEW.id;
          INSERT INTO facet SELECT NEW.id,c.project,j.key,v.value FROM clips c,json_each(NEW.confirmed) j,json_each(j.value) v
          WHERE c.id=NEW.id AND c.active=1 AND j.key IN ('time','weather','scene','road_shape','road_surface','junction','traffic_sign','objects','events');
        END;
        CREATE TRIGGER IF NOT EXISTS publish_evidence_update AFTER UPDATE OF confirmed ON evidence_records
        WHEN NEW.policy='clip-evidence-v2' AND EXISTS(SELECT 1 FROM clip_label_settings WHERE key='canonical' AND value='1')
        AND EXISTS(SELECT 1 FROM clips WHERE id=NEW.id AND src_hash=NEW.source_hash)
        BEGIN
          UPDATE clips SET tags=NEW.confirmed WHERE id=NEW.id AND src_hash=NEW.source_hash;
          DELETE FROM facet WHERE id=NEW.id;
          INSERT INTO facet SELECT NEW.id,c.project,j.key,v.value FROM clips c,json_each(NEW.confirmed) j,json_each(j.value) v
          WHERE c.id=NEW.id AND c.active=1 AND j.key IN ('time','weather','scene','road_shape','road_surface','junction','traffic_sign','objects','events');
        END;
        CREATE TRIGGER IF NOT EXISTS clear_evidence_delete AFTER DELETE ON evidence_records
        WHEN EXISTS(SELECT 1 FROM clip_label_settings WHERE key='canonical' AND value='1')
        BEGIN
          UPDATE clips SET tags='{}' WHERE id=OLD.id AND src_hash=OLD.source_hash;
          DELETE FROM facet WHERE id=OLD.id AND EXISTS(SELECT 1 FROM clips WHERE id=OLD.id AND src_hash=OLD.source_hash);
        END;
        CREATE TRIGGER IF NOT EXISTS enforce_canonical_tags AFTER UPDATE OF tags ON clips
        WHEN EXISTS(SELECT 1 FROM clip_label_settings WHERE key='canonical' AND value='1')
        AND NEW.tags<>COALESCE((SELECT confirmed FROM evidence_records
              WHERE id=NEW.id AND source_hash=NEW.src_hash AND policy='clip-evidence-v2'),'{}')
        BEGIN
          UPDATE clips SET tags=COALESCE((SELECT confirmed FROM evidence_records
                 WHERE id=NEW.id AND source_hash=NEW.src_hash AND policy='clip-evidence-v2'),'{}') WHERE id=NEW.id;
          DELETE FROM facet WHERE id=NEW.id;
          INSERT INTO facet SELECT NEW.id,NEW.project,j.key,v.value FROM evidence_records e,
                   json_each(e.confirmed) j,json_each(j.value) v WHERE e.id=NEW.id AND e.source_hash=NEW.src_hash
                   AND e.policy='clip-evidence-v2' AND NEW.active=1;
        END;
        CREATE TRIGGER IF NOT EXISTS enforce_canonical_facet AFTER INSERT ON facet
        WHEN EXISTS(SELECT 1 FROM clip_label_settings WHERE key='canonical' AND value='1')
        AND NOT EXISTS(SELECT 1 FROM evidence_records e JOIN clips c ON c.id=e.id,
          json_each(e.confirmed) j,json_each(j.value) v WHERE e.id=NEW.id AND c.active=1
          AND e.source_hash=c.src_hash AND e.policy='clip-evidence-v2' AND j.key=NEW.dim AND v.value=NEW.val)
        BEGIN
          DELETE FROM facet WHERE id=NEW.id AND dim=NEW.dim AND val=NEW.val;
        END;
        UPDATE clips SET tags=COALESCE((SELECT e.confirmed FROM evidence_records e
                   WHERE e.id=clips.id AND e.source_hash=clips.src_hash AND e.policy='clip-evidence-v2'),'{}')
                   WHERE active=1;
        DELETE FROM facet;
        INSERT INTO facet SELECT f.id,f.project,f.dim,f.val FROM verified_facet f
                     JOIN clips c ON c.id=f.id JOIN evidence_records e ON e.id=f.id
                     WHERE c.active=1 AND e.source_hash=c.src_hash AND e.policy='clip-evidence-v2';
        UPDATE evidence_records SET pending='{}' WHERE pending<>'{}';
        COMMIT;
        """)


def sync():
    init()
    with open(ROOT / "sync.lock", "w") as lock:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        paths = sorted(SOURCE.glob("*/clips.json"))
        if not paths:
            raise ValueError("来源索引不可用")
        for path in paths:
            project = path.parent.name
            version = stamp(path)
            with db() as c:
                if c.execute("SELECT 1 FROM deleted_projects WHERE project=?", (project,)).fetchone():
                    continue
                if c.execute(
                    "SELECT 1 FROM snapshots WHERE project=? AND stamp=?",
                    (project, version),
                ).fetchone():
                    continue
            rows = json.loads(path.read_bytes())
            if not rows or not isinstance(rows, list):
                raise ValueError("空项目或非法快照 " + project)
            # Compare the source outside the write transaction. A project with
            # one changed review should not lock the queue for a full rebuild.
            with db() as c:
                previous = dict(
                    c.execute(
                        "SELECT id,src_hash FROM clips WHERE active=1 AND project=?",
                        (project,),
                    )
                )
            changes = []
            seen = set()
            for item in rows:
                frames = item.get("frame_paths") or []
                name = str(item["clip_id"])
                video = str(item.get("video_id") or "")
                start, end = item.get("start_timestamp", 0), item.get(
                    "end_timestamp", 0
                )
                key = [
                    project,
                    name,
                    video,
                    start,
                    end,
                    frames or item.get("frame_ids"),
                ]
                uid = hashlib.sha256(
                    json.dumps(key, ensure_ascii=False).encode()
                ).hexdigest()
                if uid in seen:
                    raise ValueError("重复片段身份 " + uid)
                seen.add(uid)
                payload = pack(item)
                digest = hashlib.sha256(payload).hexdigest()
                if previous.pop(uid, None) != digest:
                    changes.append(
                        (
                            uid,
                            item,
                            name,
                            video,
                            start,
                            end,
                            len(frames),
                            payload,
                            digest,
                        )
                    )
            with db() as c:
                c.execute("BEGIN IMMEDIATE")
                c.executemany(
                    "UPDATE clips SET active=0 WHERE id=?", ((uid,) for uid in previous)
                )
                c.executemany(
                    "DELETE FROM facet WHERE id=?", ((uid,) for uid in previous)
                )
                c.executemany("DELETE FROM verified_facet WHERE id=?", ((uid,) for uid in previous))
                c.executemany("DELETE FROM review_facet WHERE id=?", ((uid,) for uid in previous))
                c.executemany("DELETE FROM evidence_queue WHERE id=?", ((uid,) for uid in previous))
                for uid, item, name, video, start, end, n, payload, digest in changes:
                    was_scheduled=c.execute("SELECT priority FROM evidence_queue WHERE id=?",(uid,)).fetchone()
                    c.execute("DELETE FROM verified_facet WHERE id=?",(uid,))
                    c.execute("DELETE FROM review_facet WHERE id=?",(uid,))
                    archive_evidence(c,uid)
                    c.execute("DELETE FROM evidence_records WHERE id=?",(uid,))
                    c.execute("DELETE FROM evidence_queue WHERE id=?",(uid,))
                    old = c.execute(
                        "SELECT status FROM clips WHERE id=?", (uid,)
                    ).fetchone()
                    vlm = item.get("vlm_result")
                    status = (
                        "REJECTED"
                        if item.get("human_rejected")
                        else item.get("decision") or ("REVIEW" if vlm else "PENDING")
                    )
                    local = c.execute(
                        "SELECT result FROM results WHERE id=?", (uid,)
                    ).fetchone()
                    if local:
                        vlm = json.loads(local[0])
                        status = "REVIEW"
                    if old and (
                        local
                        or c.execute(
                            "SELECT 1 FROM history WHERE id=?", (uid,)
                        ).fetchone()
                    ):
                        status = old["status"]
                    canonical=canonical_labels_enabled(c)
                    tags = {} if canonical else tags_of({"vlm_result": vlm} if local else item)
                    c.execute(
                        "INSERT OR REPLACE INTO clips VALUES(?,?,?,?,?,?,?,?,?,?,1,?)",
                        (
                            uid,
                            project,
                            name,
                            video,
                            start,
                            end,
                            n,
                            status,
                            int(bool(vlm)),
                            json.dumps(tags, ensure_ascii=False),
                            digest,
                        ),
                    )
                    c.execute(
                        "INSERT OR REPLACE INTO detail VALUES(?,?)", (uid, payload)
                    )
                    index_tags(c, uid, project, tags)
                    if was_scheduled or canonical:
                        import clip_refresh
                        clip_refresh.schedule_new(c,uid,digest,priority=0,force=True)
                if stamp(path) != version:
                    raise ValueError("源数据正在更新，稍后重试")
                c.execute(
                    "INSERT OR REPLACE INTO snapshots VALUES(?,?,?)",
                    (project, version, time.time()),
                )
            with _browse_cache_lock:
                _browse_cache.clear()
            print(project, len(rows), flush=True)
            del rows, changes, seen, previous


def source(c, uid):
    row = c.execute(
        "SELECT payload,src_hash FROM detail JOIN clips USING(id) WHERE id=? AND active=1",
        (uid,),
    ).fetchone()
    if not row:
        raise ValueError("片段已变更，请刷新")
    item=json.loads(zlib.decompress(row["payload"]))
    mapping=c.execute("SELECT mapping,original_video,resolved_video FROM source_remaps WHERE id=? AND source_hash=?",(uid,row["src_hash"])).fetchone()
    if mapping:
        item["original_frame_paths"]=item.get("frame_paths",[])
        item["original_video_id"]=mapping["original_video"]
        item.update(json.loads(zlib.decompress(mapping["mapping"])))
        item["source_mapping"]=dict(original_video=mapping["original_video"],resolved_video=mapping["resolved_video"],method="original_frame_index")
    return item


def judge():
    """Compatibility entry point: new judgement uses the evidence queue."""
    with db() as c:
        c.execute("INSERT OR IGNORE INTO evidence_queue SELECT id,0,'queued','waiting',?,'' FROM queue WHERE state IN ('queued','running')",(time.time(),))
        c.execute("UPDATE queue SET state='done' WHERE state IN ('queued','running')")


def launch(action):
    with open(ROOT / (action + ".log"), "ab") as log:
        return subprocess.Popen(
            [
                "/venv/bin/python" if action == "judge" else sys.executable,
                str(Path(__file__).resolve()),
                action,
            ],
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            start_new_session=True,
            env=dict(os.environ, HF_HUB_OFFLINE="1", OPENBLAS_NUM_THREADS="1"),
        )


def register_intake_records(project, records):
    """Publish a complete source-file manifest and its clips atomically."""
    init()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM deleted_projects WHERE project=?", (project,))
        old=c.execute("SELECT stamp FROM snapshots WHERE project=?", (project,)).fetchone()
        if old and old[0] != "native_intake":
            raise ValueError("项目名已被其他来源占用")
        c.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?,?)",(project,"native_intake",time.time()))
        sources = {item["video_id"] for item in records}
        for video in sources:
            c.execute("UPDATE clips SET active=0 WHERE project=? AND video=?",(project,video))
        for item in records:
            frames=item["frame_paths"]
            key=[project,item["video_id"],item["source_revision"],item["start_timestamp"],item["end_timestamp"],frames]
            uid=hashlib.sha256(json.dumps(key,ensure_ascii=False).encode()).hexdigest()
            payload=pack(item)
            c.execute("INSERT OR IGNORE INTO clips VALUES(?,?,?,?,?,?,?,?,?,?,1,?)",
                      (uid,project,item["clip_id"],item["video_id"],item["start_timestamp"],item["end_timestamp"],
                       len(frames),"PENDING",0,"{}",hashlib.sha256(payload).hexdigest()))
            c.execute("INSERT OR IGNORE INTO detail VALUES(?,?)",(uid,payload))
            c.execute("UPDATE clips SET active=1 WHERE id=?",(uid,))
            import clip_refresh
            source_hash=c.execute("SELECT src_hash FROM clips WHERE id=?",(uid,)).fetchone()[0]
            clip_refresh.schedule_new(c,uid,source_hash,priority=0)
        c.execute("DELETE FROM facet WHERE project=? AND id IN (SELECT id FROM clips WHERE project=? AND active=0)",(project,project))
        c.execute("UPDATE snapshots SET updated=? WHERE project=?",(time.time(),project))


def register_sensor_clip(project, root, frames):
    """Register a native sequence with stable source identity and no frame copies."""
    if not frames or len(frames) != len(set(frames)):
        raise ValueError("原始片段帧列表为空或重复")
    if len(frames) < 30:
        raise ValueError("至少需要 30 帧才能登记为一个 Clip")
    project = str(project).strip()
    if not project or len(project) > 80:
        raise ValueError("请输入有效项目名")
    from pathlib import Path
    timestamps = [float(Path(path).stem) for path in frames]
    item = dict(clip_id=Path(root).name, video_id=root, start_timestamp=timestamps[0],
                end_timestamp=timestamps[-1], frame_paths=frames, frame_ids=list(range(len(frames))),
                native_sensor=True)
    uid = hashlib.sha256(json.dumps([project, item["clip_id"], root, timestamps[0],
                                      timestamps[-1], frames], ensure_ascii=False).encode()).hexdigest()
    payload = pack(item)
    digest = hashlib.sha256(payload).hexdigest()
    init()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM deleted_projects WHERE project=?", (project,))
        old = c.execute("SELECT stamp FROM snapshots WHERE project=?", (project,)).fetchone()
        if old and old[0] != "native_sensor":
            raise ValueError("该项目已由旧索引管理，请使用独立多传感器项目名")
        c.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?,?)", (project,"native_sensor",time.time()))
        c.execute("INSERT OR IGNORE INTO clips VALUES(?,?,?,?,?,?,?,?,?,?,1,?)",
                  (uid,project,item["clip_id"],root,timestamps[0],timestamps[-1],len(frames),
                   "PENDING",0,"{}",digest))
        c.execute("INSERT OR IGNORE INTO detail VALUES(?,?)", (uid,payload))
        import clip_refresh
        clip_refresh.schedule_new(c,uid,digest,priority=0)
    return dict(ok=True,id=uid,project=project,frames=len(frames))


def enqueue_evidence(ids, context=True, priority=0):
    init()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        for uid in ids:
            if not c.execute("SELECT 1 FROM clips WHERE id=? AND active=1",(uid,)).fetchone():
                continue
            row=c.execute("SELECT state,context_state FROM evidence_queue WHERE id=?",(uid,)).fetchone()
            if row and (row["state"]=="running" or row["context_state"]=="running"):
                raise ValueError("Clip 正在核验")
            if row and row["state"]=="queued":
                old_priority=c.execute("SELECT priority FROM evidence_queue WHERE id=?",(uid,)).fetchone()[0]
                if old_priority<=priority:
                    raise ValueError("Clip 已在核验队列")
            if context:
                import clip_refresh
                src=c.execute("SELECT src_hash FROM clips WHERE id=?",(uid,)).fetchone()[0]
                clip_refresh.schedule_new(c,uid,src,priority=priority,force=True)
            else:
                c.execute("INSERT OR REPLACE INTO evidence_queue VALUES(?,?,'queued','disabled',?,'')",(uid,priority,time.time()))


def enqueue_history(project=None):
    """Refresh active historical evidence for the current fusion version."""
    init()
    import clip_refresh
    with db() as c:
        ids=None
        if project:
            ids=[r[0] for r in c.execute("SELECT id FROM clips WHERE active=1 AND project=?",(project,))]
        count=clip_refresh.schedule(c,ids)
    return dict(ok=True,queued=count)


def evidence_revision(row):
    return hashlib.sha256(row["evidence"]+row["confirmed"].encode()+(row["context"] or b"")).hexdigest()


def archive_evidence(c,uid):
    row=c.execute("SELECT * FROM evidence_records WHERE id=?",(uid,)).fetchone()
    if row:
        revision=evidence_revision(row)
        c.execute("INSERT OR IGNORE INTO evidence_versions VALUES(?,?,?,?,?,?,?,?,?)",
                  (uid,revision,row["policy"],row["source_hash"],row["confirmed"],row["pending"],row["evidence"],row["context"],row["updated"]))


def derive_quality(row):
    summary=json.loads(zlib.decompress(row["evidence"]))["summary"]
    context=json.loads(zlib.decompress(row["context"])) if row["context"] else {}
    confirmed=json.loads(row["confirmed"])
    if row["policy"]!="clip-evidence-v2":
        confirmed={d:v["values"] for d,v in summary.get("manual",{}).items()}
    return quality.quality(json.loads(row["tags"]),confirmed,summary,context)


def refresh_quality(c,uid):
    row=c.execute("""SELECT e.*,c.tags FROM evidence_records e JOIN clips c USING(id)
                     WHERE e.id=? AND c.active=1 AND c.src_hash=e.source_hash""",(uid,)).fetchone()
    if not row:
        raise ValueError("证据已失效")
    decisions=derive_quality(row)
    c.executemany("INSERT OR REPLACE INTO clip_quality VALUES(?,?,?,?,?,?,?)",
                  [(uid,d,v["state"],quality.QUALITY_VERSION,row["source_hash"],row["updated"],
                    json.dumps(v,ensure_ascii=False)) for d,v in decisions.items()])
    return decisions


QUALITY_JOIN=""" FROM clips c LEFT JOIN evidence_records e ON c.id=e.id AND c.src_hash=e.source_hash
 LEFT JOIN clip_quality k ON k.id=c.id AND k.src=c.src_hash AND k.updated=e.updated
 AND k.version=? AND k.dim=? """


def quality_counts(c,project,dim=None):
    total=c.execute("SELECT count(*) FROM clips WHERE active=1 AND project=?",(project,)).fetchone()[0]
    counts={d:dict.fromkeys(quality.STATES,0) for d in ([dim] if dim else DIM_GROUPS)}
    for entry in counts.values():
        entry["unknown"]=total
    sql="""SELECT k.dim,k.state,count(*) FROM clip_quality k JOIN clips c USING(id)
           JOIN evidence_records e USING(id) WHERE c.active=1 AND c.project=? AND k.version=?
           AND k.src=c.src_hash AND e.source_hash=k.src AND e.updated=k.updated AND k.state!='unknown'"""
    for d,state,n in c.execute(sql+(" AND k.dim=?" if dim else "")+" GROUP BY 1,2",
                               [project,quality.QUALITY_VERSION]+([dim] if dim else [])):
        counts[d][state]=n
        counts[d]["unknown"]-=n
    return counts


def write_evidence(uid,source_hash,result,summary):
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT project,src_hash,active FROM clips WHERE id=?",(uid,)).fetchone()
        if not row or not row["active"] or row["src_hash"]!=source_hash:
            raise ValueError("Clip 源索引在判定期间发生变化")
        confirmed=dict(summary["confirmed"])
        previous=c.execute("SELECT evidence FROM evidence_records WHERE id=? AND source_hash=?",(uid,source_hash)).fetchone()
        if previous:
            manual=json.loads(zlib.decompress(previous[0]))["summary"].get("manual",{})
            summary["manual"]=manual
            for dim,decision in manual.items():
                confirmed[dim]=decision["values"]
                summary["pending"][dim]=[]
        # Do not restore unreviewed historical project guesses. Only explicit
        # face-review detections from this pass may enter the pending sign facet.
        pending_signs = []
        if "traffic_sign" not in summary.get("manual", {}):
            reviews = quality.sign_review_candidates(result.get("frames", []))
            pending_signs = sorted({r["label"] for r in reviews} - set(confirmed.get("traffic_sign", [])))
        summary["pending"]={"traffic_sign":pending_signs} if pending_signs else {}
        archive_evidence(c,uid)
        # A new detection pass invalidates stale contextual review.
        c.execute("INSERT OR REPLACE INTO evidence_records VALUES(?,?,?,?,?,?,NULL,?)",
                  (uid,result["policy"],source_hash,json.dumps(confirmed,ensure_ascii=False),
                   json.dumps(summary["pending"],ensure_ascii=False),pack(dict(detection=result,summary=summary)),time.time()))
        c.execute("DELETE FROM verified_facet WHERE id=?",(uid,))
        c.executemany("INSERT INTO verified_facet VALUES(?,?,?,?)",
                      ((uid,row["project"],dim,val) for dim,values in confirmed.items() for val in values))
        c.execute("DELETE FROM review_facet WHERE id=?",(uid,))
        c.executemany("INSERT INTO review_facet VALUES(?,?,?,?)",((uid,row["project"],dim,val) for dim,values in confirmed.items() for val in values))
        c.executemany("INSERT INTO review_facet VALUES(?,?,?,?)",
                      ((uid,row["project"],"traffic_sign",val) for val in pending_signs))
        refresh_quality(c,uid)
        publish_verified(c,uid,row["project"],confirmed)
        c.execute("UPDATE clips SET judged=1,status=CASE WHEN status='PENDING' THEN 'REVIEW' ELSE status END WHERE id=?",(uid,))
        c.execute("UPDATE evidence_queue SET state='done',updated=?,error='' WHERE id=?",(time.time(),uid))
        c.execute("UPDATE queue SET state='done',error='' WHERE id=?",(uid,))


def publish_final_tags(c, uid, project, policy="clip-evidence-v3"):
    """Single authoritative 9-dim Clip tag record + open dictionary, called by every write path."""
    c.execute("CREATE TABLE IF NOT EXISTS label_dict(dim TEXT,label TEXT,source TEXT,first_seen REAL,last_seen REAL,PRIMARY KEY(dim,label))")
    c.execute("CREATE TABLE IF NOT EXISTS clip_final_tags(id TEXT PRIMARY KEY,project TEXT,tags TEXT,policy TEXT,updated REAL)")
    confirmed={d:[] for d in DIM_GROUPS}; observed={d:[] for d in DIM_GROUPS}
    for _dim in DIM_GROUPS:
        confirmed[_dim]=sorted(set(canonical_label(r[0]) for r in c.execute("SELECT val FROM verified_facet WHERE id=? AND dim=?", (uid,_dim))))
        observed[_dim]=sorted(set(canonical_label(r[0]) for r in c.execute("SELECT val FROM review_facet WHERE id=? AND dim=?", (uid,_dim))) - set(confirmed[_dim]))
    record=c.execute("SELECT source_hash,context,evidence FROM evidence_records WHERE id=?",(uid,)).fetchone()
    context=json.loads(zlib.decompress(record["context"])) if record and record["context"] else {}
    manual=json.loads(zlib.decompress(record["evidence"]))["summary"].get("manual",{}) if record else {}
    from clip_weak_evidence import accepted as accepted_weak
    weak=accepted_weak(context,confirmed,manual) if context.get("weak_tags") else {}
    no_label={d:v for d,v in context.get("no_label",{}).items() if not confirmed.get(d) and not weak.get(d)}
    c.execute("DELETE FROM weak_facet WHERE id=?",(uid,))
    c.execute("DELETE FROM none_facet WHERE id=?",(uid,))
    if record:
        c.executemany("INSERT INTO none_facet VALUES(?,?,?,?,?)",[(uid,project,d,"无",record["source_hash"]) for d in no_label])
        c.executemany("INSERT INTO weak_facet VALUES(?,?,?,?,?)",[(uid,project,d,v,record["source_hash"]) for d,values in weak.items() for v in values])
    final_tags={}
    for _dim in DIM_GROUPS:
        weak_values=weak.get(_dim,[])
        pending=[] if _dim in no_label else sorted(set(observed[_dim])-set(weak_values))
        accepted=["无"] if _dim in no_label else sorted(set(confirmed[_dim])|set(weak_values))
        _all=sorted(set(accepted)|set(pending))
        final_tags[_dim]={"labels":accepted,"verified":confirmed[_dim],"weak":weak_values,"observed":pending,
                          "status":"verified" if confirmed[_dim] else "weak" if weak_values else "none" if _dim in no_label else "pending" if pending else "unknown",
                          "no_label":no_label.get(_dim), "policy":policy}
        for _lab in _all:
            c.execute("INSERT INTO label_dict(dim,label,source,first_seen,last_seen) VALUES(?,?,?,?,?) "
                      "ON CONFLICT(dim,label) DO UPDATE SET last_seen=excluded.last_seen, source=excluded.source",
                      (_dim,_lab,"verified" if _lab in confirmed[_dim] else "weak" if _lab in weak_values else "none" if _dim in no_label else "observed",time.time(),time.time()))
    c.execute("INSERT OR REPLACE INTO clip_final_tags VALUES(?,?,?,?,?)",
              (uid,project,json.dumps(final_tags,ensure_ascii=False),policy,time.time()))
    return final_tags


def write_context(uid,source_hash,result,expected_revision=None):
    """Keep fresh model proposals in their own distribution."""
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        row=c.execute("SELECT e.confirmed,e.pending,e.evidence,c.project FROM evidence_records e JOIN clips c USING(id) WHERE e.id=? AND e.source_hash=? AND c.src_hash=? AND c.active=1",(uid,source_hash,source_hash)).fetchone()
        if not row:raise ValueError("检测证据版本已变更")
        if expected_revision and hashlib.sha256(row["evidence"]).hexdigest()!=expected_revision:
            raise ValueError("检测证据已更新，请重新复判")
        archive_evidence(c,uid)
        stored=json.loads(zlib.decompress(row["evidence"]))
        confirmed=json.loads(row["confirmed"])
        pending=json.loads(row["pending"])
        manual=stored["summary"].get("manual",{})
        # Luminance inside an enclosed structure cannot establish outdoor time.
        if set(result.get("agreed",{}).get("scene",[])) & {"隧道","地下停车场"} and "time" not in manual:
            result.setdefault("retractions",[]).append(dict(dim="time",values=confirmed.get("time",[]),reason="隧道或地下停车场内部亮度不能判定户外时段"))
            pending["time"]=sorted(set(pending.get("time",[])+confirmed.get("time",[])))
            confirmed["time"]=[]
            c.execute("DELETE FROM verified_facet WHERE id=? AND dim='time'",(uid,))
            c.execute("DELETE FROM review_facet WHERE id=? AND dim='time'",(uid,))
        for dim,values in result.get("verified",{}).items():
            if dim not in DIM_GROUPS or dim in manual:continue
            confirmed[dim]=sorted(set(values))
            pending[dim]=sorted(set(pending.get(dim,[]))-set(values))
            c.execute("DELETE FROM verified_facet WHERE id=? AND dim=?",(uid,dim))
            c.executemany("INSERT INTO verified_facet VALUES(?,?,?,?)",[(uid,row["project"],dim,v) for v in confirmed[dim]])
        for dim,values in result.get("candidate",{}).items():
            if dim not in DIM_GROUPS or dim in manual:continue
            c.execute("DELETE FROM review_facet WHERE id=? AND dim=?",(uid,dim))
            # Keep free-form historical/observed labels (e.g. 加塞/急减速) as observed;
            # never discard them just because the current rule did not confirm them.
            c.executemany("INSERT OR IGNORE INTO review_facet VALUES(?,?,?,?)",[(uid,row["project"],dim,v) for v in sorted(set(values)|set(confirmed.get(dim,[]))|set(pending.get(dim,[])))])
        _final = publish_final_tags(c, uid, row["project"], result.get("policy", "clip-evidence-v2"))
        pending={d:list(_final[d]["observed"]) for d in DIM_GROUPS}
        publish_verified(c,uid,row["project"],confirmed)
        c.execute("UPDATE evidence_records SET context=?,confirmed=?,pending=?,updated=? WHERE id=?",
                  (pack(result),json.dumps(confirmed,ensure_ascii=False),json.dumps(pending,ensure_ascii=False),time.time(),uid))
        refresh_quality(c,uid)
        c.execute("UPDATE evidence_queue SET context_state='done',updated=?,error='' WHERE id=?",(time.time(),uid))


def evidence_status(project=None):
    with db() as c:
        where=" WHERE c.active=1";args=[]
        if project:where+=" AND c.project=?";args.append(project)
        detection=dict(c.execute("SELECT e.state,count(*) FROM evidence_queue e JOIN clips c USING(id)"+where+" GROUP BY e.state",args))
        context=dict(c.execute("SELECT e.context_state,count(*) FROM evidence_queue e JOIN clips c USING(id)"+where+" GROUP BY e.context_state",args))
        recovered=c.execute("SELECT count(*) FROM source_remaps r JOIN clips c USING(id)"+where+" AND r.source_hash=c.src_hash",args).fetchone()[0]
        unresolved=c.execute("SELECT count(*) FROM source_recovery_attempts r JOIN clips c USING(id)"+where+" AND r.source_hash=c.src_hash",args).fetchone()[0]
        return dict(detection=detection,context=context,recovered=recovered,unresolved_sources=unresolved)


def evidence_detail(c,uid,revision=None):
    row=c.execute("SELECT e.*,c.tags FROM evidence_records e JOIN clips c USING(id) WHERE e.id=? AND e.source_hash=c.src_hash AND c.active=1",(uid,)).fetchone()
    if revision and (not row or evidence_revision(row)!=revision):
        row=c.execute("SELECT policy,source_hash,confirmed,pending,evidence,context,updated FROM evidence_versions WHERE id=? AND revision=?",(uid,revision)).fetchone()
    if not row:return None
    stored=json.loads(zlib.decompress(row["evidence"]))
    summary=stored["summary"]
    from model_feedback import visible
    from perception_scenarios import TITLES
    return dict(policy=row["policy"],revision=evidence_revision(row),source_hash=row["source_hash"],models=stored["detection"]["models"],source_lineage=stored["detection"].get("source_lineage"),confirmed=json.loads(row["confirmed"]),pending=json.loads(row["pending"]),
                event_types=TITLES,event_feedback=visible(ROOT,uid,"event").get(row["source_hash"],{}),
                weak_tags=(json.loads(zlib.decompress(row["context"])).get("weak_tags",{}) if row["context"] else {}),
                quality=derive_quality(row) if "tags" in row.keys() else None,quality_version=quality.QUALITY_VERSION,
                frames=summary["frames"],object_policy=summary.get("object_policy"),proof=summary["proof"],manual=summary.get("manual",{}),motion_candidates=summary["motion_candidates"],
                scenario_candidates=summary.get("scenario_candidates", [])+(
                    json.loads(zlib.decompress(row["context"])).get("contextual_scenarios",[]) if row["context"] else []),
                speed_bump_candidates=summary.get("speed_bump_candidates", []),
                context=json.loads(zlib.decompress(row["context"])) if row["context"] else None,updated=row["updated"])


_browse_cache = {}
_browse_cache_lock = threading.Lock()


def parse_tag_filters(raw_tags):
    tag_groups = {}
    if raw_tags:
        try:
            pairs = json.loads(raw_tags) if isinstance(raw_tags, str) else raw_tags
        except (TypeError, ValueError):
            raise ValueError("无效标签筛选")
        if not isinstance(pairs, list) or len(pairs) > 30:
            raise ValueError("无效标签筛选")
        for pair in pairs:
            if isinstance(pair, dict):
                pair = (pair.get("dim"), pair.get("val"))
            if not isinstance(pair, (list, tuple)) or len(pair) != 2 or not all(isinstance(v,str) for v in pair):
                raise ValueError("无效标签筛选")
            td, tv = pair[0], pair[1].strip()
            if td not in DIM_GROUPS or not tv or len(tv) > 120:
                raise ValueError("无效标签筛选")
            tag_groups.setdefault(td, [])
            if tv not in tag_groups[td]:
                tag_groups[td].append(tv)
    return tag_groups


def tag_predicate(project, tag_groups, table="accepted_facet"):
    where, args = "", []
    for td, vals in tag_groups.items():
        members = DIM_GROUPS.get(td, [td])
        phd = ",".join("?" for _ in members)
        phv = ",".join("?" for _ in vals)
        where += (
            " AND id IN (SELECT id FROM " + table + " WHERE project=? AND dim IN (" + phd +
            ") AND val IN (" + phv + "))"
        )
        args.extend([project] + members + vals)
    return where, args


def project_selection_query(project, filters):
    if not project:
        raise ValueError("请选择 Clip 项目")
    where, args = tag_predicate(project, parse_tag_filters(filters))
    sql = """ FROM clips WHERE project=? AND active=1
        AND status IN ('REVIEW','APPROVED','AUTO_PASS')
        AND EXISTS (SELECT 1 FROM evidence_queue q JOIN evidence_records e USING(id)
          WHERE q.id=clips.id AND q.state='done' AND q.context_state='done'
          AND e.source_hash=clips.src_hash AND e.context IS NOT NULL)""" + where
    return sql, [project]+args


def project_selection_count(project, filters):
    sql, args = project_selection_query(project, filters)
    with db() as c:
        return c.execute("SELECT count(*)"+sql, args).fetchone()[0]


def project_clip_ids(project, filters):
    sql, args = project_selection_query(project, filters)
    cursor = ""
    while True:
        with db() as c:
            rows = c.execute("SELECT id"+sql+" AND id>? ORDER BY id LIMIT 128", args+[cursor]).fetchall()
        if not rows:
            return
        for row in rows:
            cursor = row[0]
            yield cursor


def project_candidates(project, filters, stride):
    for uid in project_clip_ids(project, filters):
        try:
            yield from candidates(project, [uid], stride, require_verified=True)
        except (ValueError, OSError, KeyError) as exc:
            print("Skip unavailable Clip", uid, str(exc), flush=True)


def browse(q):
    if q.get("review_batch"):
        from clip_calibration import handle
        return handle(ROOT,q["review_batch"])
    if q.get("id"):
        return _browse_uncached(q)
    key = (str(ROOT),tuple(sorted(q.items())))
    with _browse_cache_lock:
        cached = _browse_cache.get(key)
        if cached and time.monotonic() - cached[0] < 3:
            return cached[1]
    result = _browse_uncached(q)
    with _browse_cache_lock:
        if len(_browse_cache) >= 128:
            _browse_cache.clear()
        _browse_cache[key] = (time.monotonic(), result)
    return result


def _browse_uncached(q,scene=None):
    scope=q.get("scope") or "accepted"
    with db() as c:
        if scope not in ("accepted","verified","review"):scope="accepted"
        # Accepted labels include verified and evidence-backed weak values.
        # Model-only candidates remain in the review view.
        table={"accepted":"accepted_facet","verified":"verified_facet","review":"review_facet"}[scope]
        c.execute("BEGIN")
        c.execute("CREATE TABLE IF NOT EXISTS sim_links(clip_uid TEXT, job TEXT, module TEXT, status TEXT, pool_id TEXT, updated REAL, PRIMARY KEY(clip_uid,job))")
        if q.get("id"):
            uid = q["id"]
            if q.get("revision"):
                ev=evidence_detail(c,uid,q["revision"])
                if not ev:raise ValueError("未找到该证据修订")
                return dict(ok=True,id=uid,evidence=ev)
            x = source(c, uid)
            local = c.execute("SELECT * FROM results WHERE id=?", (uid,)).fetchone()
            info = dict(
                c.execute(
                    "SELECT name,video,start,end,n,status,tags FROM clips WHERE id=?",
                    (uid,),
                ).fetchone()
            )
            info["verified_tags"]=json.loads(info["tags"])
            info["weak_tags"]={}
            for label in c.execute("SELECT dim,val FROM weak_facet WHERE id=? AND src=(SELECT src_hash FROM clips WHERE id=?)",(uid,uid)):
                info["weak_tags"].setdefault(label["dim"],[]).append(label["val"])
            info["no_label"]={r[0]:"无" for r in c.execute("SELECT dim FROM none_facet WHERE id=? AND src=(SELECT src_hash FROM clips WHERE id=?)",(uid,uid))}
            info["tags"]={d:["无"] if d in info["no_label"] else sorted(set(info["verified_tags"].get(d,[]))|set(info["weak_tags"].get(d,[]))) for d in DIM_GROUPS}
            if x.get("source_mapping"):
                info["start"],info["end"]=x.get("start_timestamp"),x.get("end_timestamp")
            kind = data_kind(x)
            return dict(
                **info,
                evidence=evidence_detail(c,uid),
                simulation_eligible=simulation_eligible(c,uid),
                native_sensor=bool(x.get("native_sensor")),
                data_kind=kind,
                has_lidar=kind in ("GT", "Lidar"),
                has_annotations=kind == "GT",
                source_mapping=x.get("source_mapping"),
                ok=True,
                model=MODEL if local else "历史判定",
                frames=len(x.get("frame_paths") or []),
                result=json.loads(local["result"]) if local else x.get("vlm_result"),
                human=x.get("human_tags"),
                final=x.get("final_tags"),
                history=[
                    dict(r)
                    for r in c.execute(
                        "SELECT * FROM history WHERE id=? ORDER BY at DESC LIMIT 50",
                        (uid,),
                    )
                ],
            )
        projects = [
            dict(r)
            for r in c.execute("SELECT project,updated FROM snapshots ORDER BY project")
        ]
        if not projects:
            raise ValueError("正在建立片段索引，请稍后刷新")
        project = q.get("project") or next(
            (r["project"] for r in projects if "东南亚" in r["project"]),
            projects[0]["project"],
        )
        if q.get("all_dims") == "1":
            total = c.execute("SELECT count(*) FROM clips WHERE project=? AND active=1",(project,)).fetchone()[0]
            # Only use the shadow when its committed watermark exactly matches
            # this SQLite snapshot. Any lag or outage uses the canonical query.
            try:
                import clip_pg_business_read
                shadow=clip_pg_business_read.distribution(c,project,table,DIM_GROUPS)
            except ImportError:
                shadow=None
            if shadow is not None:
                dimensions,coverage=shadow
            else:
                dimensions,coverage={},{}
                for key, members in DIM_GROUPS.items():
                    placeholders = ",".join("?" for _ in members)
                    predicate = " WHERE id NOT IN (SELECT id FROM clips WHERE project=? AND active=0) AND project=? AND dim IN (" + placeholders + ")"
                    params = [project, project] + list(members)
                    dimensions[key] = [dict(r) for r in c.execute(
                        "SELECT val,count(DISTINCT id) n FROM "+table + predicate + " GROUP BY val ORDER BY n DESC LIMIT 80",params
                    )]
                    if q.get("view")!="options":
                        coverage[key] = c.execute("SELECT count(DISTINCT id) FROM "+table + predicate,params).fetchone()[0]
            if q.get("view")=="options":
                return dict(ok=True,project=project,dimensions=dimensions,scope=scope)
            statuses=dict(c.execute("SELECT status,count(*) FROM clips WHERE active=1 AND project=? GROUP BY status",(project,)))
            return dict(ok=True, project=project, projects=projects, total=total,
                        quality=quality_counts(c,project),
                        statuses=statuses, dimensions=dimensions, coverage=coverage, scope=scope, evidence_status=evidence_status(project))
        args = [project]
        where = " WHERE active=1 AND project=?"
        if scene is not None:
            if __package__:
                from .scene_clip_view import bind
            else:
                from scene_clip_view import bind
            members=bind(c,scene)
            where+=" AND id IN (SELECT uid FROM scene_members)"
        dim = q.get("dim") or "time"
        dim_members = DIM_GROUPS.get(dim, [dim])
        dim_ph = ",".join("?" for _ in dim_members)
        tag_groups = parse_tag_filters(q.get("tag_filters"))
        if q.get("quality"):
            if q["quality"] not in quality.STATES or dim not in DIM_GROUPS:
                raise ValueError("无效质量筛选")
            where+=" AND id IN (SELECT c.id"+QUALITY_JOIN+"WHERE c.project=? AND coalesce(k.state,'unknown')=?)"
            args.extend([quality.QUALITY_VERSION,dim,project,q["quality"]])
        if q.get("job") in ("queued", "running", "failed", "done"):
            where += " AND id IN (SELECT id FROM evidence_queue WHERE state=?)"
            args.append(q["job"])
        if q.get("status"):
            where += " AND status=?"
            args.append(q["status"])
        tag_where, tag_args = tag_predicate(project, tag_groups, table)
        where += tag_where
        args.extend(tag_args)
        if q.get("val") and not tag_groups:
            where += (
                " AND id IN (SELECT id FROM "+table+" WHERE project=? AND dim IN (" + dim_ph + ") AND val=?)"
            )
            args.extend([project] + dim_members + [q["val"]])
        search = str(q.get("q") or "").strip()[:512]
        uid_search = search.lower()
        id_prefix = bool(uid_search) and len(uid_search)<=64 and all(ch in "0123456789abcdef" for ch in uid_search)
        if search:
            if id_prefix and len(uid_search)==64:
                where += " AND id=?"
                args.append(uid_search)
            elif id_prefix:
                where += " AND ((id>=? AND id<?) OR instr(name,?) OR instr(video,?))"
                args.extend([uid_search,uid_search+"g",search,search])
            else:
                where += " AND (instr(name,?) OR instr(video,?))"
                args.extend([search,search])
        cursor = q.get("after", "")
        if cursor and (len(cursor) != 64 or any(ch not in "0123456789abcdef" for ch in cursor)):
            raise ValueError("无效分页游标")
        indexed=None
        if scene is None and search and not id_prefix and not q.get("quality") and q.get("job") not in ("queued","running","failed","done") and not tag_groups:
            try:
                import clip_pg_business_read
                indexed=clip_pg_business_read.search_page(c,project,table,dim_members,q.get("val") or "",
                    q.get("status") or "",search,q.get("page",1),cursor,CLIP_PAGE_SIZE)
            except ImportError:
                indexed=None
        if indexed is None:
            total = c.execute("SELECT count(*) FROM clips" + where, args).fetchone()[0]
            page = max(1, min(int(q.get("page", 1)), (total + CLIP_PAGE_SIZE - 1) // CLIP_PAGE_SIZE))
            page_where=where+(" AND id>?" if cursor else "")
            page_args=args+([cursor] if cursor else [])
            offset=0 if cursor else (page-1)*CLIP_PAGE_SIZE
        else:
            total,page,matched=indexed
            page_where=where+(" AND id IN ("+",".join("?" for _ in matched)+")" if matched else " AND 0")
            page_args=args+matched
            offset=0
        items = []
        for r in c.execute(
            "SELECT id,name,video,start,end,n,status,tags FROM clips"
            + page_where
            + (" ORDER BY (SELECT position FROM scene_members WHERE uid=clips.id)" if scene is not None else " ORDER BY id")
            + " LIMIT ? OFFSET ?",
            page_args + [CLIP_PAGE_SIZE,offset],
        ):
            item = dict(r)
            if scene is not None:
                item["scene_hit"]=members[item["id"]]
                if item["scene_hit"].get("raw_ref"):
                    from model_feedback import visible
                    key=item["scene_hit"]["raw_ref"]["source"]
                    owner=item["scene_hit"]["raw_ref"].get("asset_clip") or item["id"]
                    item["scene_hit"]["feedback"]=visible(ROOT,owner,"raw_event").get(key,{})
            item["tags"] = json.loads(r["tags"])
            detail_row=c.execute("SELECT payload FROM detail WHERE id=?",(r["id"],)).fetchone()
            try:
                source_meta=json.loads(zlib.decompress(detail_row["payload"])) if detail_row else {}
            except Exception:
                source_meta={}
            item["native_sensor"]=bool(source_meta.get("native_sensor"))
            kind=data_kind(source_meta)
            item["data_kind"]=kind
            item["has_lidar"]=kind in ("GT", "Lidar")
            item["has_annotations"]=kind == "GT"
            ev=c.execute("SELECT confirmed,pending FROM evidence_records WHERE id=? AND policy='clip-evidence-v2' AND source_hash=(SELECT src_hash FROM clips WHERE id=evidence_records.id AND active=1)",(r["id"],)).fetchone()
            item["evidence_checked"]=bool(ev)
            item["pending_tags"]=json.loads(ev["pending"]) if ev else {}
            item["verified_tags"]=json.loads(ev["confirmed"]) if ev else {}
            item["weak_tags"]={}
            for label in c.execute("SELECT dim,val FROM weak_facet WHERE id=? AND src=(SELECT src_hash FROM clips WHERE id=?)",(r["id"],r["id"])):
                item["weak_tags"].setdefault(label["dim"],[]).append(label["val"])
            item["no_label"]={label[0]:"无" for label in c.execute("SELECT dim FROM none_facet WHERE id=? AND src=(SELECT src_hash FROM clips WHERE id=?)",(r["id"],r["id"]))}
            item["accepted_tags"]={d:["无"] if d in item["no_label"] else sorted(set(item["verified_tags"].get(d,[]))|set(item["weak_tags"].get(d,[]))) for d in DIM_GROUPS}
            item["simulation_eligible"]=simulation_eligible(c,r["id"])
            decision=c.execute("SELECT k.state"+QUALITY_JOIN+"WHERE c.id=?",(quality.QUALITY_VERSION,dim,r["id"])).fetchone()
            item["quality"]=decision[0] or "unknown"
            if scope=="accepted":
                item["tags"]=item["accepted_tags"]
            elif scope=="verified":
                item["tags"]=json.loads(ev["confirmed"]) if ev else {}
            elif scope=="review":
                item["tags"]={}
                for facet in c.execute("SELECT dim,val FROM review_facet WHERE id=?",(r["id"],)):
                    item["tags"].setdefault(facet["dim"],[]).append(facet["val"])
            item["sim"] = [dict(x) for x in c.execute(
                "SELECT job,module,status,pool_id,updated FROM sim_links WHERE clip_uid=? ORDER BY updated DESC LIMIT 5", (r["id"],))]
            state = c.execute(
                "SELECT state,error FROM evidence_queue WHERE id=?", (r["id"],)
            ).fetchone()
            if state:
                item.update(dict(state))
            items.append(item)
        # Page contents and active-job polling remain authoritative. The closed
        # picker never consumes aggregate quality, facets or evidence history.
        if q.get("view") == "cards" and scene is None:
            active = {}
            for state in ("queued", "running"):
                active[state] = bool(c.execute(
                    "SELECT 1 FROM evidence_queue e CROSS JOIN clips c ON c.id=e.id "
                    "WHERE e.state=? AND c.project=? AND c.active=1 LIMIT 1",
                    (state,project)).fetchone())
            return dict(ok=True, view="cards", project=project, projects=projects,
                        total=total, page=page, page_size=CLIP_PAGE_SIZE, items=items,
                        scope=scope, jobs=active, syncing=bool(_sync and _sync.poll() is None),
                        sync_error=bool(_sync and _sync.poll() not in (None,0)))
        statuses = dict(
            c.execute(
                "SELECT status,count(*) FROM clips WHERE active=1 AND project=? GROUP BY status",
                (project,),
            )
        )
        facets = [
            dict(r)
            for r in c.execute(
                "SELECT val,count(DISTINCT id) n FROM "+table+" WHERE id NOT IN (SELECT id FROM clips WHERE project=? AND active=0) AND project=? AND dim IN (" + dim_ph + ") GROUP BY val ORDER BY n DESC LIMIT 80",
                [project, project] + dim_members,
            )
        ]
        jobs = dict(
            c.execute(
                "SELECT state,count(*) FROM evidence_queue JOIN clips USING(id) WHERE active=1 AND project=? GROUP BY state",
                (project,),
            )
        )
        return dict(
            ok=True,
            syncing=bool(_sync and _sync.poll() is None),
            **({"task":scene["task"],"scene_scope":scene} if scene is not None else {}),
            sync_error=bool(_sync and _sync.poll() not in (None, 0)),
            projects=projects,
            project=project,
            total=total,
            page=page,
            page_size=CLIP_PAGE_SIZE,
            items=items,
            statuses=statuses,
            facets=facets, quality=quality_counts(c,project,dim)[dim],
            jobs=jobs, scope=scope, evidence_status=evidence_status(project),
        )


def ids_checked(ids):
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= 100
        or not all(isinstance(x, str) and len(x) == 64 for x in ids)
    ):
        raise ValueError("请选择 1 至 100 个片段")
    return list(dict.fromkeys(ids))


def verify_dimension(body):
    uid=ids_checked(body.get("ids"))[0]
    dim=body.get("dim")
    values=body.get("values")
    frames=body.get("frames")
    note=str(body.get("note") or "").strip()
    if dim not in DIM_GROUPS or not isinstance(values,list) or not all(isinstance(v,str) and 0<len(v)<=80 for v in values):
        raise ValueError("维度或标签无效")
    # Manual review is open-vocabulary: new observed labels are allowed.
    if not note or not isinstance(frames,list) or not frames or not all(type(i) is int for i in frames):
        raise ValueError("需提供实际证据帧及复核理由")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        item=c.execute("SELECT project,n,src_hash FROM clips WHERE id=? AND active=1",(uid,)).fetchone()
        row=c.execute("SELECT confirmed,pending,evidence,context FROM evidence_records WHERE id=? AND source_hash=?",(uid,item["src_hash"] if item else "")).fetchone()
        if not row or any(i<0 or i>=item["n"] for i in frames):
            raise ValueError("Clip 未完成逐帧核验或帧号无效")
        if dim=="events" and values and len(set(frames))<2:
            raise ValueError("事件需至少两帧证据")
        if c.execute("SELECT 1 FROM evidence_queue WHERE id=? AND state IN ('queued','running')",(uid,)).fetchone():
            raise ValueError("检测正在更新，请稍后复核")
        archive_evidence(c,uid)
        confirmed=json.loads(row["confirmed"])
        pending=json.loads(row["pending"])
        confirmed[dim]=sorted(set(values))
        pending[dim]=sorted(set(pending.get(dim,[]))-set(values))
        stored=json.loads(zlib.decompress(row["evidence"]))
        stored["summary"].setdefault("manual",{})[dim]=dict(values=confirmed[dim],frames=sorted(set(frames)),note=note,at=time.time())
        context=json.loads(zlib.decompress(row["context"])) if row["context"] else {}
        context.get("weak_tags",{}).pop(dim,None)
        context.get("weak_evidence",{}).pop(dim,None)
        context.get("no_label",{}).pop(dim,None)
        if not confirmed[dim] and context.get("completion_policy"):
            context.setdefault("no_label",{})[dim]={"value":"无","reason":"人工复核未发现可用标签","policy":context["completion_policy"]}
        pending[dim]=[]
        c.execute("UPDATE evidence_records SET confirmed=?,pending=?,evidence=?,context=?,updated=? WHERE id=?",(json.dumps(confirmed,ensure_ascii=False),json.dumps(pending,ensure_ascii=False),pack(stored),pack(context) if row["context"] else None,time.time(),uid))
        c.execute("DELETE FROM verified_facet WHERE id=? AND dim=?",(uid,dim))
        c.executemany("INSERT INTO verified_facet VALUES(?,?,?,?)",[(uid,item["project"],dim,v) for v in confirmed[dim]])
        c.execute("DELETE FROM review_facet WHERE id=? AND dim=?",(uid,dim))
        c.executemany("INSERT INTO review_facet VALUES(?,?,?,?)",[(uid,item["project"],dim,v) for v in confirmed[dim]])
        refresh_quality(c,uid)
        publish_final_tags(c,uid,item["project"],"manual-review-v1")
        publish_verified(c,uid,item["project"],confirmed)
        latest=evidence_revision(c.execute("SELECT * FROM evidence_records WHERE id=?",(uid,)).fetchone())
        c.execute("UPDATE clip_refresh SET new_revision=? WHERE id=? AND src=? AND completed IS NOT NULL",(latest,uid,item["src_hash"]))
        c.execute("INSERT INTO history VALUES(?,?,?,?)",(uid,time.time(),"verify_dimension",json.dumps(dict(dim=dim,values=values,frames=frames,note=note),ensure_ascii=False)))
    return dict(ok=True)


def act(body):
    action = body.get("action")
    if action=="mine_scene":
        if "job_action" in body:
            if body["job_action"]=="clips":
                if __package__:
                    from .scene_clip_view import load_scope
                else:
                    from scene_clip_view import load_scope
                return load_scope(ROOT,body.get("job"),body)
            if __package__:
                from . import scene_jobs
            else:
                import scene_jobs
            return scene_jobs.handle(ROOT,body)
        if __package__:
            from . import perception_engine as engine
        else:
            import perception_engine as engine
        return engine.search_page(ROOT,{k:v for k,v in body.items() if k!="action"})
    if action=="calibration_vote":
        from clip_calibration import handle
        return handle(ROOT,body.get("review_batch"),body)
    if action=="learn_event":
        from model_feedback import event
        uid=ids_checked(body.get("ids"))[0]
        with db() as c:
            clip=c.execute("SELECT src_hash,video FROM clips WHERE id=? AND active=1",(uid,)).fetchone()
            row=c.execute("SELECT * FROM evidence_records WHERE id=? AND source_hash=?",
                          (uid,clip["src_hash"] if clip else "")).fetchone()
            if not row or evidence_revision(row)!=body.get("evidence_revision"):
                raise ValueError("检测证据已变化，请刷新后标注")
            frames=json.loads(zlib.decompress(row["evidence"]))["detection"]["frames"]
            version=event(ROOT,uid,clip,evidence_revision(row),frames,body)
            if body.get("scene_job"):
                from scene_jobs import record_review
                record_review(ROOT,body["scene_job"],uid,body,version)
            return dict(ok=True,revision=version)
    if action == "sync":
        start_sync()
        return dict(ok=True)
    if action=="verify_dimension":
        return verify_dimension(body)
    if action=="rejudge_history":
        return enqueue_history(body.get("project"))
    if action=="judge":
        enqueue_evidence(ids_checked(body.get("ids")),True,0)
        return dict(ok=True)
    ids = ids_checked(body.get("ids"))
    if action not in ("APPROVED", "REJECTED", "REVIEW"):
        raise ValueError("不支持该操作")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        for uid in ids:
            r=c.execute("SELECT status FROM clips WHERE id=? AND active=1",(uid,)).fetchone()
            if not r or c.execute("SELECT 1 FROM evidence_queue WHERE id=? AND state IN ('queued','running')",(uid,)).fetchone():
                raise ValueError("片段已失效或正在判定")
            c.execute("UPDATE clips SET status=? WHERE id=?",(action,uid))
            c.execute("INSERT INTO history VALUES(?,?,?,?)",(uid,time.time(),action,str(body.get("note") or "")[:500]))
    return dict(ok=True)


import threading

_guard = threading.Lock()
_worker = None
_sync = None


def start_sync():
    global _sync
    with _guard:
        if _sync is None or _sync.poll() is not None:
            _sync = launch("sync")


def ensure_worker():
    global _worker
    with _guard:
        if _worker and _worker.is_alive():
            return

        def monitor():
            global _worker
            while True:
                with _guard:
                    with db() as c:
                        if not c.execute(
                            "SELECT 1 FROM queue WHERE state IN ('running','queued')"
                        ).fetchone():
                            _worker = None
                            return
                try:
                    if launch("judge").wait() == 0:
                        continue
                except OSError:
                    pass
                with db() as c:
                    c.execute(
                        "UPDATE queue SET state='failed',error='模型进程中断，请重试' WHERE state IN ('running','queued')"
                    )

        _worker = threading.Thread(target=monitor, daemon=True)
        _worker.start()


def evidence_lineage(c,uid):
    row=c.execute("SELECT e.policy,e.source_hash,e.confirmed,e.evidence,e.context,c.tags FROM evidence_records e JOIN clips c USING(id) WHERE e.id=? AND c.active=1 AND e.source_hash=c.src_hash",(uid,)).fetchone()
    if not row:return None
    digest=evidence_revision(row)
    context=json.loads(zlib.decompress(row["context"])) if row["context"] else {}
    source_release=context.get("perception_release") or {"release":context.get("ru_focus_revision") or context.get("context_fusion_policy") or row["policy"], "stage":"clip-evidence"}
    if context.get("weak_review_policy"):source_release=dict(source_release,weak_evidence_policy=context["weak_review_policy"])
    return dict(evidence_policy=row["policy"],evidence_source_hash=row["source_hash"],evidence_revision=digest,
                verified_tags=json.loads(row["confirmed"]),weak_tags=context.get("weak_tags",{}),
                no_label=context.get("no_label",{}),accepted_tags={dim:["无"] if dim in context.get("no_label",{}) else sorted(set(values)|set(context.get("weak_tags",{}).get(dim,[]))) for dim,values in json.loads(row["confirmed"]).items()},quality_version=quality.QUALITY_VERSION,
                perception_release=source_release,
                dimension_states={d:v["state"] for d,v in derive_quality(row).items()})


def validate_source_revision(item):
    if not item.get("source_revision"):return
    try:st=os.stat(item["video_id"])
    except OSError as exc:raise ValueError("Clip 原始帧不完整：源录像不可访问") from exc
    if f"{st.st_size}:{st.st_mtime_ns}"!=item["source_revision"]:
        raise ValueError("Clip 原始帧不完整：源数据版本已变更")


def validate_evidence_source(c,uid,paths):
    from clip_evidence import Detector,frame_version
    row=c.execute("SELECT evidence FROM evidence_records WHERE id=?",(uid,)).fetchone()
    frames=json.loads(zlib.decompress(row[0]))["detection"]["frames"] if row else []
    if len(frames)!=len(paths):raise ValueError("Clip 证据帧数量已变更")
    for path,frame in zip(paths,frames):
        if path!=frame["path"] or not frame.get("source_version") or frame_version(path)!=frame["source_version"]:
            raise ValueError("Clip 证据源帧版本已变更，请重新核验")
        if not frame.get("source_sha256"):
            raise ValueError("Clip 尚未完成源图片内容核验，请重新核验")
        if "/.ad-ref-v1/" in str(path):
            _,_,digest=Detector.read_versioned(path)
        else:
            sha=hashlib.sha256()
            with open(path,"rb") as file:
                for chunk in iter(lambda:file.read(1024*1024),b""):sha.update(chunk)
            digest=sha.hexdigest()
        if digest!=frame["source_sha256"] or frame_version(path)!=frame["source_version"]:
            raise ValueError("Clip 原始帧内容已变更，请重新核验")


def frame_times(item, project):
    paths=item["frame_paths"]
    if not paths or len(set(paths))!=len(paths):
        raise ValueError("帧列表为空或重复")
    times=item.get("frame_timestamps")
    if not times and item.get("start_timestamp") is not None and item.get("frame_ids") and not item.get("native_sensor"):
        with closing(sqlite3.connect("file:/opt/ad_mining/workspace/mining.db?mode=ro",uri=True)) as metadata:
            times=[]
            for vector,path in zip(item["frame_ids"],paths):
                rows=metadata.execute("""SELECT a.frame_index,a.asset_metadata FROM assets a
                    JOIN projects p ON p.id=a.project_id WHERE p.name=? AND a.vector_id=? AND a.image_path=?""",
                    (project,vector,path)).fetchall()
                if len(rows)!=1:
                    raise ValueError("历史帧元数据缺失或不唯一")
                index,raw=rows[0]
                src=json.loads(raw or "{}").get("video_source",{})
                if index is None or src.get("video_path")!=item["video_id"] or src.get("frame_index")!=index:
                    raise ValueError("历史帧与源录像不匹配")
                times.append(src.get("timestamp"))
    if times is None:
        return [None]*len(paths)
    if (len(times)!=len(paths) or not all(type(t) in (int,float) and math.isfinite(t) for t in times)
            or any(a>=b for a,b in zip(times,times[1:]))
            or item.get("start_timestamp") is not None and times[0]<item["start_timestamp"]
            or item.get("end_timestamp") is not None and times[-1]>item["end_timestamp"]):
        raise ValueError("帧时间轴缺失、重复、逆序或越界")
    return times


def simulation_eligible(c, uid):
    """A completed source-aligned Clip can proceed to module-specific preflight."""
    row=c.execute("""SELECT c.status,q.state,q.context_state,e.context IS NOT NULL AS has_context
                     FROM clips c JOIN evidence_queue q USING(id) JOIN evidence_records e USING(id)
                     WHERE c.id=? AND c.active=1 AND e.source_hash=c.src_hash""",(uid,)).fetchone()
    return bool(row and row["status"] in ("REVIEW","APPROVED","AUTO_PASS")
                and row["state"]=="done" and row["context_state"]=="done" and row["has_context"])


def candidates(project, ids, stride, require_verified=False):
    with db() as c:
        c.execute("BEGIN")
        for uid in ids_checked(ids):
            r = c.execute(
                "SELECT name,status FROM clips WHERE id=? AND project=? AND active=1",
                (uid, project),
            ).fetchone()
            if (
                not r
                or not simulation_eligible(c,uid)
            ):
                raise ValueError("片段判定未完成、已驳回或项目不匹配，暂不能建池")
            lineage=evidence_lineage(c,uid)
            if require_verified and not lineage:
                raise ValueError("Clip 尚未完成逐帧证据核验，禁止建池")
            x = source(c, uid)
            frames = x.get("frame_paths") or []
            validate_source_revision(x)
            if require_verified:validate_evidence_source(c,uid,frames)
            times=frame_times(x,project) if require_verified else x.get("frame_timestamps") or [None]*len(frames)
            if __package__:from . import frame_tags
            else:import frame_tags
            confirmed=frame_tags.confirmed_for_paths(project,frames[::stride])
            for i in range(0, len(frames), stride):
                path = frames[i]
                yield dict(
                    path=path,
                    asset_id=uid + "_" + str(i),
                    name=os.path.basename(path),
                    clip_uid=uid,
                    clip_id=r["name"],
                    clip_frame=i,
                    clip_status=r["status"],
                    source_video=x.get("video_id"),
                    source_original_video=x.get("original_video_id"),
                    source_original_frame=(x.get("original_frame_paths") or [None]*len(frames))[i],
                    clip_start=x.get("start_timestamp"),
                    source_revision=x.get("source_revision"),
                    frame_timestamp=times[i],
                    frame_tags=confirmed.get(str(path),[]),
                    **(lineage or {}),
                )


_thumb_slots = threading.BoundedSemaphore(3)


def thumbnail(uid, index, size=None, paths=None):
    from PIL import ImageOps
    import io

    if paths is None:
        with db() as c:
            paths = source(c, uid).get("frame_paths") or []
    if not paths or index >= len(paths) or index < -1:
        raise ValueError("帧不可用")
    path = Path(paths[len(paths) // 2 if index == -1 else index])
    size = size or ((384, 216) if index == -1 else (1080, 608))
    stamp_key = hashlib.sha256(
        (str(path) + stamp(path) + str(index == -1) + str(size)).encode()
    ).hexdigest()
    # Keep previews in memory only: playback/review never writes an extra frame copy.
    with _preview_lock:
        cached = _preview_mem.get(stamp_key)
        if cached is not None:
            _preview_mem.move_to_end(stamp_key)
    if cached is not None:
        return cached
    with _thumb_slots:
        import source_frames
        with source_frames.image(path) as im:
            orientation = im.getexif().get(274, 1)
            im.draft("RGB", size[::-1] if orientation in (5, 6, 7, 8) else size)
            preview = ImageOps.exif_transpose(im) if orientation != 1 else im
            preview.thumbnail(size)
            buf = io.BytesIO()
            preview.convert("RGB").save(buf, format="JPEG", quality=76 if index == -1 or size == (720, 405) else 83)
            data = buf.getvalue()
    with _preview_lock:
        _preview_mem[stamp_key] = data
        _preview_mem.move_to_end(stamp_key)
        while len(_preview_mem)>256:
            _preview_mem.popitem(last=False)
    return data


def thumbnail_batch(uid, indices):
    """Return length-prefixed JPEGs in request order, decoding sequentially."""
    import struct
    if not 1 <= len(indices) <= 8:
        raise ValueError("预览帧数量应为 1–8")
    with db() as c:
        paths = source(c, uid).get("frame_paths") or []
    if any(i < 0 or i >= len(paths) for i in indices):
        raise ValueError("帧不可用")
    payload = bytearray()
    try:
        for index in indices:
            try:
                data = thumbnail(uid, index, (720, 405), paths=paths)
            except (OSError, ValueError):
                data = b""
            payload.extend(struct.pack(">I", len(data)))
            payload.extend(data)
    finally:
        # The video reader retains its sequential decoder in the request thread.
        if any("/.ad-ref-v1/" in paths[i] for i in indices):
            import source_frames
            source_frames.reader().close_decoder()
    return payload


from collections import OrderedDict
_preview_mem = OrderedDict()
_preview_lock = threading.Lock()


def frame_boxes(uid):
    """Return evidence-backed track boxes when a fresh record exists."""
    with db() as c:
        row=c.execute("SELECT evidence,confirmed,context FROM evidence_records e JOIN clips c USING(id) WHERE e.id=? AND c.active=1 AND e.source_hash=c.src_hash",(uid,)).fetchone()
        paths=(source(c,uid).get("frame_paths") or []) if row else []
    if row:
        data=json.loads(zlib.decompress(row[0]))
        accepted=json.loads(row["confirmed"])
        frames={str(f["index"]):dict(width=f.get("width",0),height=f.get("height",0),boxes=[])
                for f in data["detection"]["frames"]
                if 0 <= f["index"] < len(paths) and str(f.get("path")) == str(paths[f["index"]])}
        for dim in ("objects","traffic_sign"):
            for label,tracks in data["summary"]["proof"].get(dim,{}).items():
                display_dim=dim
                if dim=="objects" and label in accepted.get("static_obstacles",[]) and label not in accepted.get("objects",[]):
                    display_dim="static_obstacles"
                if label not in accepted.get(display_dim,[]):continue
                for track in tracks:
                    for i,box,score in zip(track["frames"],track["boxes"],track.get("scores",[track["max_conf"]]*len(track["frames"]))):
                        f=frames.get(str(i))
                        if not f or not f["width"] or not f["height"]:continue
                        f["boxes"].append(dict(label=label,confidence=score,box=[v*(f["width"] if j%2==0 else f["height"]) for j,v in enumerate(box)],
                                               _source=track.get("source") or "vision", _dim=display_dim))
        # YOLO-World static-obstacle boxes (verified). Stored on the context record; newer
        # records carry every above-threshold box per label, older ones only the best box.
        static_accepted=set(accepted.get("static_obstacles") or [])
        context_data=json.loads(zlib.decompress(row["context"])) if row["context"] else {}
        static_obs=(context_data.get("static_obstacle_observations") or {}).get("observations") or []
        static_seen=set()
        for obs in static_obs:
            label=obs.get("label")
            if label not in static_accepted:continue
            obs_boxes=obs.get("boxes") or []
            if not obs_boxes and obs.get("best_box_norm") is not None and obs.get("best_frame_index") is not None:
                obs_boxes=[dict(frame_index=obs["best_frame_index"],score=obs.get("score"),box_norm=obs["best_box_norm"])]
            for b in obs_boxes:
                f=frames.get(str(b.get("frame_index")))
                bn=b.get("box_norm")
                if not f or not bn or not f["width"] or not f["height"]:continue
                key=(label,b.get("frame_index"),tuple(bn))
                if key in static_seen:continue
                static_seen.add(key)
                f["boxes"].append(dict(label=label,confidence=b.get("score",obs.get("score",0)) or 0,
                                       box=[v*(f["width"] if j%2==0 else f["height"]) for j,v in enumerate(bn)],
                                       static_obstacle=True,_source="static",_dim="static_obstacles"))
        for obs in context_data.get("geometry",{}).get("static_boxes",[]):
            label=obs.get("label")
            f=frames.get(str(obs.get("frame_index")))
            bn=obs.get("box_norm")
            if label not in static_accepted or not f or not bn or not f["width"] or not f["height"]:
                continue
            box=[v*(f["width"] if j%2==0 else f["height"]) for j,v in enumerate(bn)]
            if any(b.get("label")==label and b.get("_source")=="static" and
                   box[0]<=b["box"][0] and box[1]<=b["box"][1] and box[2]>=b["box"][2] and box[3]>=b["box"][3]
                   for b in f["boxes"]):
                continue
            polygon=[[point[0]*f["width"],point[1]*f["height"]] for point in obs.get("polygon",[])]
            f["boxes"].append(dict(label=label,confidence=None,box=box,polygon=polygon,
                                   _source="semantic_mask",_dim="static_obstacles"))
        # Camera detections outline visible pixels more tightly than projected
        # 3D annotations. Preserve unmatched projection evidence separately.
        vehicle_labels={"小车","大车","公交车"}
        def overlap(a,b):
            ix=max(0.0,min(a[2],b[2])-max(a[0],b[0])); iy=max(0.0,min(a[3],b[3])-max(a[1],b[1]))
            inter=ix*iy; aa=max(0.0,(a[2]-a[0])*(a[3]-a[1])); ab=max(0.0,(b[2]-b[0])*(b[3]-b[1]))
            if inter<=0 or min(aa,ab)<=0:return False
            return inter/min(aa,ab)>=.55 or inter/(aa+ab-inter)>=.25
        from clip_evidence import object_detections, overlap as box_iou
        detection_by_index={str(f["index"]):f for f in data["detection"]["frames"]}
        accepted_objects=set(accepted.get("objects") or [])
        for index,f in frames.items():
            if not f["width"] or not f["height"]:
                continue
            # A track can omit a real single-frame detection, for example when
            # a vehicle changes detector class. Show strong direct pixel boxes as
            # candidates without promoting them to verified Clip labels.
            vision_boxes=[b for b in f["boxes"] if b.get("_dim")=="objects" and b.get("_source")!="xml_annotation"]
            for det in object_detections(detection_by_index[index]):
                raw_label=det["label"]
                vehicle=raw_label in vehicle_labels
                if det["score"]<.65 or not (raw_label in accepted_objects or vehicle and accepted_objects & vehicle_labels):
                    continue
                box=[v*(f["width"] if j%2==0 else f["height"]) for j,v in enumerate(det["box"])]
                if any(box_iou(box,b["box"])>=.5 for b in vision_boxes):
                    continue
                candidate=dict(label="机动车" if vehicle else raw_label,confidence=det["score"],box=box,
                               _source="vision_candidate",_dim="objects")
                f["boxes"].append(candidate)
                vision_boxes.append(candidate)
            vehicle_boxes=[b for b in vision_boxes if b.get("label") in vehicle_labels or b.get("label")=="机动车"]
            if vehicle_boxes:
                f["boxes"]=[b for b in f["boxes"] if not (
                    b.get("_dim")=="objects" and b.get("_source")=="xml_annotation" and b.get("label") in vehicle_labels
                    and any(overlap(b["box"],x["box"]) for x in vehicle_boxes))]
            for b in f["boxes"]:
                b["source"]=b.pop("_source",None); b.pop("_dim",None)
        # Return source-aligned confirmed tracks and separately marked visual candidates.
        return dict(ok=True,frames=frames,raw_sign_frames={},total_boxes=sum(len(f["boxes"]) for f in frames.values()),scope="verified")
    with db() as c:
        if canonical_labels_enabled(c):return dict(ok=True,frames={},raw_sign_frames={},total_boxes=0,scope="unverified")


    import sqlite3
    try:
        import mining_bridge
    except Exception:
        mining_bridge = None

    with db() as c:
        row = c.execute("SELECT project FROM clips WHERE id=? AND active=1", (uid,)).fetchone()
        proj_name = row["project"] if row else ""
        src = source(c, uid)
        fids = src.get("frame_ids") or []
    if not fids:
        return {"ok": True, "frames": {}, "total_boxes": 0}

    db_path = getattr(mining_bridge, "MINING_DB", "/opt/ad_mining/workspace/mining.db")
    if not os.path.isfile(db_path):
        return {"ok": True, "frames": {}, "total_boxes": 0}

    vid_to_idx = {int(fid): i for i, fid in enumerate(fids) if fid is not None}
    frames_out = {}
    total_boxes = 0
    mc = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=5)
    try:
        pid = None
        if proj_name:
            pr = mc.execute(
                "SELECT id FROM projects WHERE name=? OR display_name=? LIMIT 1",
                (proj_name, proj_name),
            ).fetchone()
            if pr:
                pid = int(pr[0])
        int_vids = list(vid_to_idx.keys())
        for start in range(0, len(int_vids), 400):
            chunk = int_vids[start:start + 400]
            ph = ",".join("?" * len(chunk))
            if pid is not None:
                rows = mc.execute(
                    f"SELECT vector_id, width, height, detections FROM assets WHERE project_id=? AND vector_id IN ({ph})",
                    [pid] + chunk,
                ).fetchall()
            else:
                rows = mc.execute(
                    f"SELECT vector_id, width, height, detections FROM assets WHERE vector_id IN ({ph})",
                    chunk,
                ).fetchall()
            for vid, w, h, det_raw in rows:
                idx = vid_to_idx.get(int(vid))
                if idx is None:
                    continue
                boxes = mining_bridge._parse_boxes(det_raw) if mining_bridge else []
                total_boxes += len(boxes)
                frames_out[str(idx)] = {
                    "width": int(w or 0),
                    "height": int(h or 0),
                    "boxes": boxes,
                }
    finally:
        mc.close()
    return {"ok": True, "frames": frames_out, "total_boxes": total_boxes}


def queue_summary():
    with db() as c:
        return [dict(row) for row in c.execute("""
        SELECT project,state,count(*) n FROM evidence_queue JOIN clips USING(id)
        WHERE active=1 AND state IN ('running','queued','failed')
        GROUP BY project,state ORDER BY project,state
    """)]


def clip_progress():
    """Per-project real progress for Task Center (detect + context stages)."""
    init()
    with db() as c:
        return [dict(r) for r in c.execute("""
            SELECT c.project,
              count(*) total,
              sum(CASE WHEN q.state='done' THEN 1 ELSE 0 END) detect_done,
              sum(CASE WHEN q.state='running' THEN 1 ELSE 0 END) detect_running,
              sum(CASE WHEN q.state='queued' THEN 1 ELSE 0 END) detect_queued,
              sum(CASE WHEN q.state='failed' THEN 1 ELSE 0 END) detect_failed,
              sum(CASE WHEN q.context_state='done' THEN 1 ELSE 0 END) context_done,
              sum(CASE WHEN q.context_state='running' THEN 1 ELSE 0 END) context_running,
              sum(CASE WHEN q.context_state='waiting' THEN 1 ELSE 0 END) context_waiting,
              sum(CASE WHEN q.context_state='failed' THEN 1 ELSE 0 END) context_failed,
              CASE WHEN EXISTS(SELECT 1 FROM clip_task_controls t
                               WHERE t.project=c.project AND t.paused=1) THEN 1 ELSE 0 END paused
            FROM evidence_queue q JOIN clips c ON c.id=q.id
            WHERE c.active=1 GROUP BY c.project ORDER BY total DESC
        """)]


def clip_task_set_paused(project, paused):
    """Pause/resume new detect/context batches for one CLIP project task."""
    project=str(project or '').strip()
    if not project:
        raise ValueError('缺少 Clip 项目')
    init()
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute("""INSERT INTO clip_task_controls(project,paused,updated) VALUES(?,?,?)
                     ON CONFLICT(project) DO UPDATE SET paused=excluded.paused,updated=excluded.updated""",
                  (project,1 if paused else 0,time.time()))
    return dict(project=project,paused=bool(paused))


def record_simulation(pool_id, job, module="tsr", status="done", job_dir=None):
    """Link the immutable input pool to actual per-Clip render outcomes."""
    if not pool_id or not job_dir:
        return 0
    folder=Path(job_dir)
    pool_path=folder/"source_pool.json"
    if not pool_path.is_file():
        return 0
    pool=json.loads(pool_path.read_text(encoding="utf8"))
    if pool.get("pool_id") != pool_id:
        raise ValueError("清洗池快照身份不一致")
    sources={os.path.realpath(fr["path"]):fr["clip_uid"] for fr in pool.get("frames",[])
             if fr.get("path") and fr.get("clip_uid")}
    rendered=set()
    passed=set()
    for annotation in (folder/"annotations").glob("*.json"):
        row=json.loads(annotation.read_text(encoding="utf8"))
        uid=sources.get(os.path.realpath(row.get("source_path") or ""))
        if uid:
            rendered.add(uid)
            if row.get("quality",{}).get("passed") is True:
                passed.add(uid)
    with db() as c:
        for uid in set(sources.values()):
            result=status if status!="done" else "qc_passed" if uid in passed else "rendered" if uid in rendered else "no_output"
            c.execute("INSERT OR REPLACE INTO sim_links VALUES(?,?,?,?,?,?)",
                      (uid,str(job),module,result,pool_id,time.time()))
    return len(set(sources.values()))


def intake_enqueue(project, root, step=1, event_window=False, sample_every=10,
                   window_seconds=15, stride_seconds=7.5):
    project = str(project or "").strip()
    if not project or len(project) > 80:
        raise ValueError("请输入项目名")
    try:
        step=int(step or 1)
    except (TypeError,ValueError):
        raise ValueError("抽帧步长无效")
    if not 1<=step<=100:
        raise ValueError("抽帧步长需在 1-100 之间（1=全收/默认）")
    try:
        sample_every=int(sample_every or 10)
        window_seconds=float(window_seconds or 15)
        stride_seconds=float(stride_seconds or 7.5)
    except (TypeError,ValueError):
        raise ValueError("事件窗口参数无效")
    if not 1<=sample_every<=100:
        raise ValueError("事件采样倍率需在 1-100 之间")
    if window_seconds<=0 or stride_seconds<=0 or stride_seconds>window_seconds:
        raise ValueError("窗口步长需大于 0 且不超过窗口秒数")
    root = os.path.realpath(root)
    if not os.path.isdir(root) or not any(root.startswith(p + "/") for p in ("/mnt", "/data")):
        raise ValueError("请选择已挂载网盘或数据目录")
    init()
    uid = hashlib.sha256((project + "\0" + root).encode()).hexdigest()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM deleted_projects WHERE project=?", (project,))
        snap = c.execute("SELECT stamp FROM snapshots WHERE project=?",(project,)).fetchone()
        if snap and snap[0] != "native_intake":
            raise ValueError("项目名已被其他来源使用")
        old = c.execute("SELECT project,root,state FROM intake WHERE project=?", (project,)).fetchone()
        if old and old["root"] != root:
            raise ValueError("该项目已关联其他原始目录")
        c.execute("""INSERT OR IGNORE INTO intake
            (id,project,root,state,created,updated,error,step,event_window,sample_every,window_seconds,window_stride)
            VALUES(?,?,?,'queued',?,?,'',?,?,?,?,?)""",
                  (uid,project,root,time.time(),time.time(),step,int(bool(event_window)),sample_every,window_seconds,stride_seconds))
        if old and old["state"] in ("failed","done"):
            c.execute("""UPDATE intake SET state='queued',updated=?,error='',step=?,event_window=?,
                         sample_every=?,window_seconds=?,window_stride=? WHERE id=?""",
                      (time.time(),step,int(bool(event_window)),sample_every,window_seconds,stride_seconds,uid))
    return dict(ok=True, id=uid, project=project, step=step, event_window=bool(event_window),
                sample_every=sample_every, window_seconds=window_seconds, stride_seconds=stride_seconds)


def intake_work():
    """One durable intake worker. Legacy importer maintains authoritative asset index."""
    import fcntl
    with open(ROOT/"intake.lock","w") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with db() as c:
            c.execute("UPDATE intake SET state='queued',error='',updated=? WHERE state='running'",(time.time(),))
        while True:
            with db() as c:
                c.execute("BEGIN IMMEDIATE")
                row=c.execute("SELECT * FROM intake WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
                if not row:
                    return
                row=dict(row)
                c.execute("UPDATE intake SET state='running',updated=? WHERE id=?",(time.time(),row["id"]))
            try:
                log_path=ROOT/(row["id"]+".intake.log")
                with open(log_path,"ab") as log:
                    proc=subprocess.run(["/opt/ad_mining/venv/bin/python",
                                         str(Path(__file__).with_name("raw_intake.py")),
                                         row["project"],row["root"]],
                                         stdout=log,stderr=subprocess.STDOUT,timeout=7200,
                                         env=dict(os.environ,RAW_INTAKE_ID=row["id"],RAW_INTAKE_STEP=str(row.get("step") or 1),
                                                  RAW_EVENT_WINDOW="1" if row.get("event_window") else "0",
                                                  RAW_SAMPLE_EVERY=str(row.get("sample_every") or 10),
                                                  RAW_WINDOW_SECONDS=str(row.get("window_seconds") or 15),
                                                  RAW_WINDOW_STRIDE=str(row.get("window_stride") or 7.5)))
                if proc.returncode:
                    raise RuntimeError("原始导入失败，请查看导入记录")
                with db() as c:
                    count=c.execute("SELECT count(*) FROM clips WHERE project=? AND active=1",(row["project"],)).fetchone()[0]
                    if not count:
                        raise RuntimeError("入库后尚未找到可用 Clip")
                    c.execute("UPDATE intake SET state='done',updated=? WHERE id=?",(time.time(),row["id"]))
            except Exception as exc:
                with db() as c:
                    c.execute("UPDATE intake SET state='failed',updated=?,error=? WHERE id=?",
                              (time.time(),str(exc)[:300],row["id"]))


def intake_jobs():
    with db() as c:
        return [dict(r) for r in c.execute(
            "SELECT intake.*,coalesce(p.files,0) files,coalesce(p.frames,0) frames,coalesce(p.current,'') current FROM intake LEFT JOIN intake_progress p USING(id) ORDER BY intake.updated DESC LIMIT 50")]


def delete_project(project):
    """Delete all platform-side state of a CLIP project; source files stay untouched."""
    project = str(project or "").strip()
    if not project:
        raise ValueError("缺少 CLIP 项目名")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        total = c.execute("SELECT count(*) FROM clips WHERE project=?", (project,)).fetchone()[0]
        if not total:
            raise ValueError("CLIP 项目不存在或已删除")
        busy = c.execute("""SELECT count(*) FROM evidence_queue q JOIN clips c ON c.id=q.id
            WHERE c.project=? AND (q.state='running' OR q.context_state='running')""", (project,)).fetchone()[0]
        if busy:
            raise ValueError("该项目仍有判定任务在运行，请先暂停或等待完成")
        ids = [r[0] for r in c.execute("SELECT id FROM clips WHERE project=?", (project,))]
        intake_ids = [r[0] for r in c.execute("SELECT id FROM intake WHERE project=?", (project,))]
        counts = {}
        if ids:
            ph = ",".join("?" * len(ids))
            # Delete every table that is keyed by the Clip id (queue, evidence,
            # versions, facets, quality, history, detail, refresh, legacy queue...).
            tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            for table in tables:
                cols = [r[1] for r in c.execute('PRAGMA table_info("' + table.replace('"', '""') + '")')]
                if "id" in cols and table not in ("clips", "intake", "snapshots", "clip_task_controls"):
                    cur = c.execute('DELETE FROM "' + table.replace('"', '""') + '" WHERE id IN (' + ph + ')', ids)
                    if cur.rowcount > 0:
                        counts[table] = counts.get(table, 0) + cur.rowcount
                if "clip_uid" in cols:
                    cur = c.execute('DELETE FROM "' + table.replace('"', '""') + '" WHERE clip_uid IN (' + ph + ')', ids)
                    if cur.rowcount > 0:
                        counts[table] = counts.get(table, 0) + cur.rowcount
                if "project" in cols and table not in ("clips", "intake", "snapshots", "clip_task_controls"):
                    cur = c.execute('DELETE FROM "' + table.replace('"', '""') + '" WHERE project=?', (project,))
                    if cur.rowcount > 0:
                        counts[table] = counts.get(table, 0) + cur.rowcount
        if intake_ids:
            ph2 = ",".join("?" * len(intake_ids))
            c.execute('DELETE FROM intake_progress WHERE id IN (' + ph2 + ')', intake_ids)
        c.execute("DELETE FROM intake WHERE project=?", (project,))
        c.execute("DELETE FROM snapshots WHERE project=?", (project,))
        c.execute("DELETE FROM clip_task_controls WHERE project=?", (project,))
        cur = c.execute("DELETE FROM clips WHERE project=?", (project,))
        counts["clips"] = cur.rowcount
        c.execute("DELETE FROM clips WHERE active=0 AND project=?", (project,))
        c.execute("INSERT OR REPLACE INTO deleted_projects(project,deleted_at) VALUES(?,?)", (project, time.time()))
        return dict(ok=True, project=project, clips=total, deleted=counts)


def record_delivery(result, source_job):
    if not result.get("ok"):
        return
    manifest=result.get("manifest")
    if not manifest or not os.path.isfile(manifest):
        raise ValueError("交付器未生成 manifest")
    key=hashlib.sha256(str(manifest).encode()).hexdigest()
    with db() as c:
        parent=c.execute("SELECT project FROM production_refs WHERE job=?",(source_job,)).fetchone()
        c.execute("INSERT OR REPLACE INTO production_refs VALUES(?,?,?,?,?,?,?,?,?)",
                  (key,"delivery",result.get("module"),"formal" if result.get("training_eligible") is True else "preview",
                   source_job,parent[0] if parent else None,result.get("count"),time.time(),manifest))


def enqueue_delivery(target, mode, items):
    """Persist a batch before returning to the browser; workers use a unique batch destination."""
    import uuid
    if mode not in ("preview","formal","camera") or not items or len(items)>100:
        raise ValueError("请选择 1 至 100 个待交付任务")
    init()
    uid=uuid.uuid4().hex
    with db() as c:
        c.execute("INSERT INTO delivery_queue VALUES(?,'queued',?,?,?,?,?,'[]','')",
                  (uid,time.time(),time.time(),target,mode,json.dumps(items,ensure_ascii=False)))
    return dict(ok=True,id=uid,target=os.path.join(target,"delivery_"+uid))


def delivery_jobs():
    with db() as c:
        data=[]
        for row in c.execute("SELECT * FROM delivery_queue ORDER BY created DESC LIMIT 100"):
            item=dict(row)
            item["items"]=json.loads(item["items"])
            item["results"]=json.loads(item["results"])
            data.append(item)
        return data


def delivery_work():
    import fcntl
    with open(ROOT/"delivery.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with db() as c:
            c.execute("UPDATE delivery_queue SET state='queued' WHERE state='running'")
        while True:
            with db() as c:
                c.execute("BEGIN IMMEDIATE")
                row=c.execute("SELECT * FROM delivery_queue WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
                if not row:return
                row=dict(row)
                c.execute("UPDATE delivery_queue SET state='running',updated=? WHERE id=?",(time.time(),row["id"]))
            results=json.loads(row["results"])
            items=json.loads(row["items"])
            target=os.path.join(row["target"],"delivery_"+row["id"])
            for item in items[len(results):]:
                try:
                    # A completed manifest survives a dashboard/worker restart.
                    expected=Path(target)/item["module"].upper()/Path(item["dir"]).name/"export_manifest.json"
                    if expected.is_file():
                        report=json.loads(expected.read_text(encoding="utf8"))
                        if row["mode"]=="camera" and not report.get("training_scope"):
                            raise ValueError("旧交付包缺少相机专项验收记录")
                        if not report.get("complete") or (row["mode"] in ("formal","camera") and report.get("training_eligible") is not True):
                            raise ValueError("已有交付清单未通过验证")
                        if row["mode"]=="camera":
                            from task_provenance import hash_file
                            if not report.get("payload_files") or report.get("module")!=item["module"]:
                                raise ValueError("交付清单缺失或模块不匹配")
                            for entry in report["payload_files"]:
                                path=(expected.parent/entry["path"]).resolve()
                                if expected.parent.resolve() not in path.parents or hash_file(str(path))["sha256"]!=entry["sha256"]:
                                    raise ValueError("交付文件已变更")
                        result=dict(ok=True,job=item["job"],module=item["module"],count=report["frames_exported"],
                                    manifest=str(expected),out=str(expected.parent),training_eligible=report.get("training_eligible",False),training_scope=report.get("training_scope"))
                    else:
                        cmd=["/opt/ad_mining/venv/bin/python",str(Path(__file__).with_name("delivery_export.py")),
                             "--module",item["module"],"--job-dir",item["dir"],"--out",target,"--mode","formal" if row["mode"]=="camera" else row["mode"]]
                        if row["mode"]=="camera":
                            cmd.append("--camera-only")
                        completed=subprocess.run(cmd,capture_output=True,text=True,timeout=7200,
                                                 env=dict(os.environ,OPENBLAS_NUM_THREADS="1"))
                        lines=completed.stdout.splitlines()
                        result=json.loads(lines[-1]) if lines else dict(ok=False,error=completed.stderr[-300:])
                    if result.get("ok"):
                        record_delivery(result,item["job"])
                    result["job"]=item["job"]
                except Exception as exc:
                    result=dict(ok=False,job=item["job"],error=str(exc)[:300])
                results.append(result)
                with db() as c:
                    c.execute("UPDATE delivery_queue SET results=?,updated=? WHERE id=?",
                              (json.dumps(results,ensure_ascii=False),time.time(),row["id"]))
            errors=[r for r in results if not r.get("ok")]
            with db() as c:
                c.execute("UPDATE delivery_queue SET state=?,updated=?,error=? WHERE id=?",
                          ("failed" if errors else "done",time.time(),
                           errors[0].get("error","导出失败") if errors else "",row["id"]))


def reconcile_production():
    """Keep a searchable manifest catalog of durable tasks and completed output."""
    entries=[]
    links=[]
    from pathlib import Path
    clean=Path("/data/avsynth/state/clean_pools")
    for p in clean.glob("CLEAN_*.json"):
        try:
            d=json.loads(p.read_text())
            entries.append((d["pool_id"],"clean",d.get("module"),d.get("state"),
                            d.get("common_dir"),d.get("project"),len(d.get("frames") or []),
                            p.stat().st_mtime,str(p)))
        except (OSError,ValueError,KeyError):
            continue
    for root in (Path("/data/render_hybrid"),Path("/data/render/tsr_v3_10")):
        for p in root.glob("*/task.json"):
            try:
                d=json.loads(p.read_text())
                job=d["job"]
                annotations=p.parent/"annotations"
                n=sum(1 for _ in annotations.glob("*.json")) if annotations.is_dir() else 0
                state="failed" if d.get("failure") else "done" if d.get("complete") else "running" if d.get("pid") and (Path("/proc")/str(d["pid"])).exists() else "unverified"
                summary=p.parent/"summary.json"
                if summary.is_file():
                    result=json.loads(summary.read_text())
                    if result.get("complete") is True:state="done"
                trajectory=p.parent/"trajectory_manifest.json"
                if trajectory.is_file():
                    result=json.loads(trajectory.read_text())
                    expected=result.get("frames_requested",result.get("frames_total"))
                    if expected and n==expected and state!="failed":state="done"
                line=d.get("clip_lineage") or {}
                entries.append((job,"simulation",d.get("module"),state,d.get("source"),
                                line.get("project"),n,p.stat().st_mtime,str(p)))
                if line.get("clip_uid"):
                    links.append((line["clip_uid"],job,d.get("module"),state,"",p.stat().st_mtime))
            except (OSError,ValueError,KeyError,TypeError):
                continue
    with db() as c:
        c.executemany("INSERT OR REPLACE INTO production_refs VALUES(?,?,?,?,?,?,?,?,?)",entries)
        c.executemany("INSERT OR REPLACE INTO sim_links VALUES(?,?,?,?,?,?)",links)


def evidence_paused():
    """Operator switch: ROOT/evidence.pause stops new detect/context batches without losing queue state."""
    return (ROOT / "evidence.pause").exists()


def startup():
    init()
    ensure_worker()
    def warm_shadow_driver():
        try:
            import clip_pg_business_read
            clip_pg_business_read.prepare()
        except (ImportError,OSError):
            pass
    threading.Thread(target=warm_shadow_driver,daemon=True).start()
    def evidence_loop(role):
        query=(
            "SELECT 1 FROM evidence_queue e JOIN clips c USING(id) WHERE c.active=1 AND e.state IN ('queued','running') LIMIT 1"
            if role=="detect" else
            "SELECT 1 FROM evidence_queue e JOIN clips c USING(id) WHERE c.active=1 AND e.state='done' AND e.context_state IN ('waiting','running') LIMIT 1"
        )
        log_name="evidence.log" if role=="detect" else "context.log"
        while True:
            try:
                if evidence_paused():
                    time.sleep(5)
                    continue
                # A dedicated supervisor may already own this worker. Its lock
                # protects the GPU, but redundant Python launches waste CPU/I/O.
                try:
                    supervised=subprocess.run(['systemctl','is-active','--quiet',
                        'clip-evidence-'+role+'.service'],stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,timeout=2).returncode==0
                except (OSError,subprocess.TimeoutExpired):
                    supervised=False
                if supervised:
                    time.sleep(10)
                    continue
                with db() as c:pending=c.execute(query).fetchone()
                if pending:
                    with open(ROOT/log_name,"ab") as log:
                        subprocess.run(["/opt/ad_mining/venv/bin/python",str(Path(__file__).with_name("clip_review_worker.py")),role],
                                       stdout=log,stderr=subprocess.STDOUT,env=dict(os.environ,HF_HUB_OFFLINE="1"))
            except (OSError,sqlite3.Error) as exc:
                print("Clip %s worker retry: %s" % (role,exc),flush=True)
            time.sleep(3 if role=="detect" else 5)
    for role in ("detect","context"):
        threading.Thread(target=evidence_loop,args=(role,),daemon=True).start()

    def recovery_loop():
        while True:
            try:
                with db() as c:
                    waiting=c.execute("""SELECT 1 FROM evidence_queue e JOIN clips c USING(id)
                        WHERE c.active=1 AND e.state='failed' AND e.error LIKE '%原始帧不完整%'
                        AND NOT EXISTS (SELECT 1 FROM source_recovery_attempts a WHERE a.id=e.id
                            AND a.source_hash=c.src_hash AND a.updated>?) LIMIT 1""",(time.time()-3600,)).fetchone()
                if waiting:
                    with open(ROOT/"source-recovery.log","ab") as log:
                        subprocess.run(["/opt/ad_mining/venv/bin/python",str(Path(__file__).with_name("clip_source_recovery.py"))],
                                       stdout=log,stderr=subprocess.STDOUT,env=os.environ)
            except (OSError,sqlite3.Error) as exc:
                print("Clip source recovery retry:",exc,flush=True)
            time.sleep(30)
    threading.Thread(target=recovery_loop,daemon=True).start()

    def intake_loop():
        while True:
            with db() as c:
                waiting=c.execute("SELECT 1 FROM intake WHERE state IN ('queued','running') LIMIT 1").fetchone()
            if waiting:
                try:
                    launch("intake").wait()
                except OSError:
                    pass
            time.sleep(5)
    threading.Thread(target=intake_loop,daemon=True).start()
    def delivery_loop():
        while True:
            with db() as c:
                waiting=c.execute("SELECT 1 FROM delivery_queue WHERE state IN ('queued','running') LIMIT 1").fetchone()
            if waiting:
                try:launch("delivery").wait()
                except OSError:pass
            time.sleep(5)
    threading.Thread(target=delivery_loop,daemon=True).start()

    def refresh():
        while True:
            try:
                reconcile_production()
            except (OSError, sqlite3.Error):
                pass
            start_sync()
            time.sleep(900)

    threading.Thread(target=refresh, daemon=True).start()


if __name__ == "__main__":
    {"sync": sync, "judge": judge, "intake": intake_work, "delivery": delivery_work}[sys.argv[1]]()
