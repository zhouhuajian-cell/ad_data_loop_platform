"""Local Clip read model. Legacy project stores are always read-only."""

import os, sys, json, sqlite3, time, hashlib, zlib, subprocess
from pathlib import Path
from contextlib import contextmanager, closing

ROOT = Path(os.environ.get("CLIP_FLOW_DIR", "/data/avsynth/state/clip_flow"))
SOURCE = Path("/opt/ad_mining/index_store")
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
}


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
        CREATE TABLE IF NOT EXISTS history(id TEXT,at REAL,action TEXT,note TEXT);
        CREATE INDEX IF NOT EXISTS trace ON history(id,at);
        CREATE TABLE IF NOT EXISTS queue(id TEXT PRIMARY KEY,state TEXT,at REAL,error TEXT);
        CREATE TABLE IF NOT EXISTS results(id TEXT PRIMARY KEY,at REAL,result TEXT);
        CREATE TABLE IF NOT EXISTS intake(id TEXT PRIMARY KEY,project TEXT,root TEXT,state TEXT,created REAL,updated REAL,error TEXT);
        CREATE TABLE IF NOT EXISTS sim_links(clip_uid TEXT,job TEXT,module TEXT,status TEXT,pool_id TEXT,updated REAL,PRIMARY KEY(clip_uid,job));
        CREATE TABLE IF NOT EXISTS production_refs(job TEXT PRIMARY KEY,stage TEXT,module TEXT,state TEXT,source TEXT,project TEXT,frames INT,updated REAL,manifest TEXT);
        CREATE TABLE IF NOT EXISTS intake_progress(id TEXT PRIMARY KEY,files INT,frames INT,current TEXT,updated REAL);
        CREATE TABLE IF NOT EXISTS delivery_queue(id TEXT PRIMARY KEY,state TEXT,created REAL,updated REAL,target TEXT,mode TEXT,items TEXT,results TEXT,error TEXT);
        """)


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
    return result


def index_tags(c, uid, project, tags):
    c.execute("DELETE FROM facet WHERE id=?", (uid,))
    c.executemany(
        "INSERT INTO facet VALUES(?,?,?,?)",
        ((uid, project, k, v) for k, vals in tags.items() for v in vals),
    )


def stamp(path):
    st = path.stat()
    return f"{st.st_size}-{st.st_mtime_ns}"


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
                for uid, item, name, video, start, end, n, payload, digest in changes:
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
                    tags = tags_of({"vlm_result": vlm} if local else item)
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
                if stamp(path) != version:
                    raise ValueError("源数据正在更新，稍后重试")
                c.execute(
                    "INSERT OR REPLACE INTO snapshots VALUES(?,?,?)",
                    (project, version, time.time()),
                )
            print(project, len(rows), flush=True)
            del rows, changes, seen, previous


def source(c, uid):
    row = c.execute(
        "SELECT payload FROM detail JOIN clips USING(id) WHERE id=? AND active=1",
        (uid,),
    ).fetchone()
    if not row:
        raise ValueError("片段已变更，请刷新")
    return json.loads(zlib.decompress(row[0]))


def judge():
    import fcntl

    with open(ROOT / "judge.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with db() as c:
            c.execute("UPDATE queue SET state='queued' WHERE state='running'")
            if not c.execute("SELECT 1 FROM queue WHERE state='queued'").fetchone():
                return
        with open("/data/render_hybrid/.objtask.lock", "a") as gpu:
            fcntl.flock(gpu, fcntl.LOCK_EX)
            try:
                sys.path.insert(0, "/opt/ad_mining")
                import torch, vlm_clip, frame_reader
                from transformers import (
                    AutoProcessor,
                    BitsAndBytesConfig,
                    Qwen2VLForConditionalGeneration,
                )

                cfg = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                )
                model = Qwen2VLForConditionalGeneration.from_pretrained(
                    MODEL,
                    device_map={"": 0},
                    local_files_only=True,
                    quantization_config=cfg,
                    torch_dtype=torch.float16,
                ).eval()
                processor = AutoProcessor.from_pretrained(
                    MODEL,
                    local_files_only=True,
                    min_pixels=256 * 28 * 28,
                    max_pixels=448 * 28 * 28,
                )
            except Exception as exc:
                with db() as c:
                    c.execute(
                        "UPDATE queue SET state='failed',error=? WHERE state='queued'",
                        (str(exc)[:250],),
                    )
                raise
            # Yield the GPU lock between batches so simulation can run.
            for _ in range(12):
                with db() as c:
                    row = c.execute(
                        "SELECT id FROM queue WHERE state='queued' ORDER BY at LIMIT 1"
                    ).fetchone()
                    if not row:
                        return
                    uid = row[0]
                    c.execute("UPDATE queue SET state='running' WHERE id=?", (uid,))
                try:
                    with db() as c:
                        paths = source(c, uid)["frame_paths"]
                    if not paths or not all(
                        frame_reader.exists(p)
                        for p in vlm_clip.sample_representative(paths, 8)
                    ):
                        raise ValueError("采样帧缺失")
                    result, _ = vlm_clip.predict_clip(model, processor, paths)
                    if not result or not result.get("scene"):
                        raise ValueError("模型没有返回有效场景")
                    tags = tags_of(dict(vlm_result=result))
                    with db() as c:
                        c.execute("BEGIN IMMEDIATE")
                        rec = c.execute(
                            "SELECT project FROM clips WHERE id=? AND active=1", (uid,)
                        ).fetchone()
                        if not rec:
                            raise ValueError("片段不再可用")
                        c.execute(
                            "INSERT OR REPLACE INTO results VALUES(?,?,?)",
                            (uid, time.time(), json.dumps(result, ensure_ascii=False)),
                        )
                        c.execute(
                            "UPDATE clips SET judged=1,status='REVIEW',tags=? WHERE id=?",
                            (json.dumps(tags, ensure_ascii=False), uid),
                        )
                        index_tags(c, uid, rec[0], tags)
                        c.execute(
                            "INSERT INTO history VALUES(?,?,?,?)",
                            (uid, time.time(), "REVIEW", MODEL),
                        )
                        c.execute(
                            "UPDATE queue SET state='done',error='' WHERE id=?", (uid,)
                        )
                except Exception as exc:
                    with db() as c:
                        c.execute(
                            "UPDATE queue SET state='failed',error=? WHERE id=?",
                            (str(exc)[:250], uid),
                        )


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
        c.execute("DELETE FROM facet WHERE project=? AND id IN (SELECT id FROM clips WHERE project=? AND active=0)",(project,project))
        c.execute("UPDATE snapshots SET updated=? WHERE project=?",(time.time(),project))


def register_sensor_clip(project, root, frames):
    """Register a native sequence with stable source identity and no frame copies."""
    if not frames or len(frames) != len(set(frames)):
        raise ValueError("原始片段帧列表为空或重复")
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
        old = c.execute("SELECT stamp FROM snapshots WHERE project=?", (project,)).fetchone()
        if old and old[0] != "native_sensor":
            raise ValueError("该项目已由旧索引管理，请使用独立多传感器项目名")
        c.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?,?)", (project,"native_sensor",time.time()))
        c.execute("INSERT OR IGNORE INTO clips VALUES(?,?,?,?,?,?,?,?,?,?,1,?)",
                  (uid,project,item["clip_id"],root,timestamps[0],timestamps[-1],len(frames),
                   "PENDING",0,"{}",digest))
        c.execute("INSERT OR IGNORE INTO detail VALUES(?,?)", (uid,payload))
    return dict(ok=True,id=uid,project=project,frames=len(frames))


def browse(q):
    with db() as c:
        c.execute("BEGIN")
        c.execute("CREATE TABLE IF NOT EXISTS sim_links(clip_uid TEXT, job TEXT, module TEXT, status TEXT, pool_id TEXT, updated REAL, PRIMARY KEY(clip_uid,job))")
        if q.get("id"):
            uid = q["id"]
            x = source(c, uid)
            local = c.execute("SELECT * FROM results WHERE id=?", (uid,)).fetchone()
            info = dict(
                c.execute(
                    "SELECT name,video,start,end,n,status,tags FROM clips WHERE id=?",
                    (uid,),
                ).fetchone()
            )
            info["tags"] = json.loads(info["tags"])
            return dict(
                **info,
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
            dimensions, coverage = {}, {}
            for key, members in DIM_GROUPS.items():
                placeholders = ",".join("?" for _ in members)
                predicate = " WHERE project=? AND dim IN (" + placeholders + ")"
                params = [project] + list(members)
                dimensions[key] = [dict(r) for r in c.execute(
                    "SELECT val,count(DISTINCT id) n FROM facet" + predicate + " GROUP BY val ORDER BY n DESC LIMIT 80",params
                )]
                coverage[key] = c.execute("SELECT count(DISTINCT id) FROM facet" + predicate,params).fetchone()[0]
            statuses=dict(c.execute("SELECT status,count(*) FROM clips WHERE active=1 AND project=? GROUP BY status",(project,)))
            return dict(ok=True, project=project, projects=projects, total=total,
                        statuses=statuses, dimensions=dimensions, coverage=coverage)
        args = [project]
        where = " WHERE active=1 AND project=?"
        dim = q.get("dim") or "time"
        dim_members = DIM_GROUPS.get(dim, [dim])
        dim_ph = ",".join("?" for _ in dim_members)
        if q.get("job") in ("queued", "running", "failed", "done"):
            where += " AND id IN (SELECT id FROM queue WHERE state=?)"
            args.append(q["job"])
        if q.get("status"):
            where += " AND status=?"
            args.append(q["status"])
        if q.get("val"):
            where += (
                " AND id IN (SELECT id FROM facet WHERE project=? AND dim IN (" + dim_ph + ") AND val=?)"
            )
            args.extend([project] + dim_members + [q["val"]])
        if q.get("q"):
            where += " AND (instr(name,?) OR instr(video,?))"
            args.extend([q["q"][:120]] * 2)
        total = c.execute("SELECT count(*) FROM clips" + where, args).fetchone()[0]
        page = max(1, min(int(q.get("page", 1)), (total + 11) // 12))
        items = []
        for r in c.execute(
            "SELECT id,name,video,start,end,n,status,tags FROM clips"
            + where
            + " ORDER BY id LIMIT 12 OFFSET ?",
            args + [(page - 1) * 12],
        ):
            item = dict(r)
            item["tags"] = json.loads(r["tags"])
            item["sim"] = [dict(x) for x in c.execute(
                "SELECT job,module,status,pool_id,updated FROM sim_links WHERE clip_uid=? ORDER BY updated DESC LIMIT 5", (r["id"],))]
            state = c.execute(
                "SELECT state,error FROM queue WHERE id=?", (r["id"],)
            ).fetchone()
            if state:
                item.update(dict(state))
            items.append(item)
        statuses = dict(
            c.execute(
                "SELECT status,count(*) FROM clips WHERE active=1 AND project=? GROUP BY status",
                (project,),
            )
        )
        facets = [
            dict(r)
            for r in c.execute(
                "SELECT val,count(DISTINCT id) n FROM facet WHERE project=? AND dim IN (" + dim_ph + ") GROUP BY val ORDER BY n DESC LIMIT 80",
                [project] + dim_members,
            )
        ]
        jobs = dict(
            c.execute(
                "SELECT state,count(*) FROM queue JOIN clips USING(id) WHERE active=1 AND project=? GROUP BY state",
                (project,),
            )
        )
        return dict(
            ok=True,
            syncing=bool(_sync and _sync.poll() is None),
            sync_error=bool(_sync and _sync.poll() not in (None, 0)),
            projects=projects,
            project=project,
            total=total,
            page=page,
            items=items,
            statuses=statuses,
            facets=facets,
            jobs=jobs,
        )


def ids_checked(ids):
    if (
        not isinstance(ids, list)
        or not 1 <= len(ids) <= 100
        or not all(isinstance(x, str) and len(x) == 64 for x in ids)
    ):
        raise ValueError("请选择 1 至 100 个片段")
    return list(dict.fromkeys(ids))


def act(body):
    action = body.get("action")
    if action == "sync":
        start_sync()
        return dict(ok=True)
    ids = ids_checked(body.get("ids"))
    if action not in ("APPROVED", "REJECTED", "REVIEW", "judge"):
        raise ValueError("不支持该操作")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        for uid in ids:
            r = c.execute(
                "SELECT status,judged FROM clips WHERE id=? AND active=1", (uid,)
            ).fetchone()
            if (
                not r
                or c.execute(
                    "SELECT 1 FROM queue WHERE id=? AND state IN ('queued','running')",
                    (uid,),
                ).fetchone()
            ):
                raise ValueError("片段已失效或正在判定")
            if action == "judge":
                if r["status"] in ("APPROVED", "REJECTED"):
                    raise ValueError("请先将已复核片段退回待复核")
                c.execute(
                    "INSERT OR REPLACE INTO queue VALUES(?,'queued',?,'')",
                    (uid, time.time()),
                )
                c.execute("UPDATE clips SET status='REVIEW' WHERE id=?", (uid,))
                c.execute(
                    "INSERT INTO history VALUES(?,?,?,?)",
                    (uid, time.time(), "REVIEW", "提交模型复判"),
                )
            else:
                c.execute("UPDATE clips SET status=? WHERE id=?", (action, uid))
                c.execute(
                    "INSERT INTO history VALUES(?,?,?,?)",
                    (uid, time.time(), action, str(body.get("note") or "")[:500]),
                )
    if action == "judge":
        ensure_worker()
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


def candidates(project, ids, stride):
    with db() as c:
        c.execute("BEGIN")
        for uid in ids_checked(ids):
            r = c.execute(
                "SELECT name,status FROM clips WHERE id=? AND project=? AND active=1",
                (uid, project),
            ).fetchone()
            if (
                not r
                or r["status"] not in ("APPROVED", "AUTO_PASS")
                or c.execute(
                    "SELECT 1 FROM queue WHERE id=? AND state IN ('running','queued')",
                    (uid,),
                ).fetchone()
            ):
                raise ValueError("片段未通过复核或项目不匹配，禁止建池")
            x = source(c, uid)
            frames = x.get("frame_paths") or []
            if x.get("source_revision"):
                st = os.stat(x["video_id"])
                current = f"{st.st_size}:{st.st_mtime_ns}"
                if current != x["source_revision"]:
                    raise ValueError("原始数据内容版本已变更，请重新导入")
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
                    clip_start=x.get("start_timestamp"),
                    source_revision=x.get("source_revision"),
                    frame_timestamp=(x.get("frame_timestamps") or [None]*len(frames))[i],
                )


_thumb_slots = threading.BoundedSemaphore(3)


def thumbnail(uid, index, size=None):
    from PIL import Image
    import io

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
    cached = _preview_mem.get(stamp_key)
    if cached is not None:
        return cached
    with _thumb_slots:
        with Image.open(path) as im:
            im.draft("RGB", size)
            im.thumbnail(size)
            buf = io.BytesIO()
            im.convert("RGB").save(buf, format="JPEG", quality=83)
            data = buf.getvalue()
    if len(_preview_mem) > 96:
        _preview_mem.clear()
    _preview_mem[stamp_key] = data
    return data


_preview_mem = {}


def frame_boxes(uid):
    """Return per-frame detection boxes from mining.db for all frames in a clip (indexed by project_id + vector_id)."""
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
        SELECT project,state,count(*) n FROM queue JOIN clips USING(id)
        WHERE active=1 AND state IN ('running','queued','failed')
        GROUP BY project,state ORDER BY project,state
    """)]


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


def intake_enqueue(project, root):
    project = str(project or "").strip()
    if not project or len(project) > 80:
        raise ValueError("请输入项目名")
    root = os.path.realpath(root)
    if not os.path.isdir(root) or not any(root.startswith(p + "/") for p in ("/mnt", "/data")):
        raise ValueError("请选择已挂载网盘或数据目录")
    init()
    uid = hashlib.sha256((project + "\0" + root).encode()).hexdigest()
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        snap = c.execute("SELECT stamp FROM snapshots WHERE project=?",(project,)).fetchone()
        if snap and snap[0] != "native_intake":
            raise ValueError("项目名已被其他来源使用")
        old = c.execute("SELECT project,root,state FROM intake WHERE project=?", (project,)).fetchone()
        if old and old["root"] != root:
            raise ValueError("该项目已关联其他原始目录")
        c.execute("INSERT OR IGNORE INTO intake VALUES(?,?,?,'queued',?,?,'')",
                  (uid,project,root,time.time(),time.time()))
        if old and old["state"] in ("failed","done"):
            c.execute("UPDATE intake SET state='queued',updated=?,error='' WHERE id=?", (time.time(),uid))
    return dict(ok=True, id=uid, project=project)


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
                                         stdout=log,stderr=subprocess.STDOUT,timeout=7200,env=dict(os.environ,RAW_INTAKE_ID=row["id"]))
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
    if mode not in ("preview","formal") or not items or len(items)>100:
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
                        if not report.get("complete") or (row["mode"]=="formal" and report.get("training_eligible") is not True):
                            raise ValueError("已有交付清单未通过验证")
                        result=dict(ok=True,job=item["job"],module=item["module"],count=report["frames_exported"],
                                    manifest=str(expected),out=str(expected.parent),training_eligible=report.get("training_eligible",False))
                    else:
                        cmd=["/opt/ad_mining/venv/bin/python",str(Path(__file__).with_name("delivery_export.py")),
                             "--module",item["module"],"--job-dir",item["dir"],"--out",target,"--mode",row["mode"]]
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


def startup():
    init()
    ensure_worker()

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
