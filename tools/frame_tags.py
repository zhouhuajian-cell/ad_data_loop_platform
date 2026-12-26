"""Frame evidence and decisions. The asset and FAISS stores remain read-only."""

import hashlib, json, sqlite3, time
from contextlib import contextmanager
from pathlib import Path

# No score-only promotion. Populate only after independent validation per policy,
# model and category. The current retrieval scores are not probabilities.
CALIBRATED = {}
MANUAL = {"三角警示牌", "减速带"}
STATES = ("human", "auto", "candidate", "rejected")
SCHEMA = """
CREATE TABLE IF NOT EXISTS frames(
 id INTEGER PRIMARY KEY, project TEXT NOT NULL, path TEXT NOT NULL, sha TEXT NOT NULL,
 UNIQUE(project,path,sha));
CREATE TABLE IF NOT EXISTS frame_assets(frame INTEGER PRIMARY KEY,project TEXT NOT NULL,asset_id TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS by_asset ON frame_assets(project,asset_id);
CREATE TABLE IF NOT EXISTS tag_dictionary(label TEXT PRIMARY KEY, parent TEXT, aliases TEXT);
CREATE TABLE IF NOT EXISTS tag_evidence(
 id INTEGER PRIMARY KEY, frame INTEGER NOT NULL, job TEXT NOT NULL, slot INTEGER NOT NULL,
 label TEXT NOT NULL, policy TEXT NOT NULL, model TEXT NOT NULL, hit TEXT NOT NULL, created REAL,
 automatic INTEGER NOT NULL, decision TEXT NOT NULL DEFAULT '', revision INTEGER NOT NULL DEFAULT 0,
 UNIQUE(job,frame,slot));
CREATE INDEX IF NOT EXISTS by_frame_label ON tag_evidence(frame,label,revision DESC);
CREATE TABLE IF NOT EXISTS tag_reviews(
 id INTEGER PRIMARY KEY, evidence INTEGER NOT NULL, decision TEXT NOT NULL, reason TEXT, created REAL);
CREATE INDEX IF NOT EXISTS by_review ON tag_reviews(evidence,id DESC);
CREATE TABLE IF NOT EXISTS asset_tags(
 frame INTEGER NOT NULL,project TEXT NOT NULL,label TEXT NOT NULL,state TEXT NOT NULL,evidence INTEGER NOT NULL,
 PRIMARY KEY(frame,label));
CREATE INDEX IF NOT EXISTS recent_tags ON asset_tags(project,state,frame);
CREATE INDEX IF NOT EXISTS tag_filter ON asset_tags(project,state,label,frame);
CREATE TABLE IF NOT EXISTS tag_statistics(
 project TEXT NOT NULL,state TEXT NOT NULL,label TEXT NOT NULL,n INTEGER NOT NULL,
 PRIMARY KEY(project,state,label));
"""


@contextmanager
def db(root):
    root = Path(root)
    root.mkdir(exist_ok=True, parents=True)
    c = sqlite3.connect(str(root / "frame-tags.sqlite3"), timeout=15)
    c.row_factory = sqlite3.Row
    try:
        if not c.execute("pragma user_version").fetchone()[0]:
            c.execute("pragma journal_mode=WAL")
            c.executescript(SCHEMA + "PRAGMA user_version=1;")
        with c:
            yield c
    finally:
        c.close()


def project(cfg):
    if len(cfg.get("directories") or []) > 1:
        # A multi-root project must not publish every tag under its first path.
        return "screen:" + (cfg.get("group") or json.dumps(sorted(cfg["directories"])))
    return cfg.get("project") or cfg.get("directory") or ""


def eligible(cfg, label, hit):
    if hit.get("simulation_only") or hit.get("decision") in ("back","reject","review"):
        return False
    if label in MANUAL or hit.get("weak_context") or hit.get("region"):
        return False
    threshold = CALIBRATED.get((cfg.get("policy"), cfg.get("detector"), label))
    prob = hit.get("calibrated_probability")
    return (
        threshold is not None
        and isinstance(prob, (float, int))
        and not isinstance(prob, bool)
        and threshold <= prob <= 1
        and hit.get("validated") is True
    )


def aggregate(c, frame, p, label):
    old = c.execute("SELECT state FROM asset_tags WHERE frame=? AND label=?", (frame, label)).fetchone()
    rows = c.execute(
        "SELECT id,decision,automatic,hit,revision FROM tag_evidence WHERE frame=? AND label=? AND (slot>=0 OR decision!='') ORDER BY revision DESC,id DESC",
        (frame, label),
    ).fetchall()
    if not rows:
        if old:
            c.execute("DELETE FROM asset_tags WHERE frame=? AND label=?", (frame, label))
            c.execute(
                "UPDATE tag_statistics SET n=n-1 WHERE project=? AND state=? AND label=?",
                (p, old[0], label),
            )
        return
    effective = {}
    for r in rows:
        if r["decision"]:
            effective.setdefault(target_key(json.loads(r["hit"])), r)
    evidence = next((r for r in effective.values() if r["decision"] == "yes"), None)
    if evidence is None:
        evidence = next(iter(effective.values()), next((r for r in rows if r["automatic"]), rows[0]))
    state = {"yes": "human", "no": "rejected"}.get(
        evidence["decision"], "auto" if evidence["automatic"] else "candidate"
    )
    c.execute(
        "INSERT OR REPLACE INTO asset_tags VALUES(?,?,?,?,?)", (frame, p, label, state, evidence["id"])
    )
    if old and old[0] == state:
        return
    if old:
        c.execute(
            "UPDATE tag_statistics SET n=n-1 WHERE project=? AND state=? AND label=?", (p, old[0], label)
        )
    c.execute(
        """INSERT INTO tag_statistics VALUES(?,?,?,1)
        ON CONFLICT(project,state,label) DO UPDATE SET n=n+1""",
        (p, state, label),
    )


def register(c, job, cfg, row, start=0):
    p = project(cfg)
    if not p or not row.get("path"):
        raise ValueError("缺少源数据路径")
    key = (p, row["path"], row["sha256"])
    c.execute("INSERT OR IGNORE INTO frames(project,path,sha) VALUES(?,?,?)", key)
    frame = c.execute("SELECT id FROM frames WHERE project=? AND path=? AND sha=?", key).fetchone()[0]
    if row.get("asset_id"):
        c.execute("INSERT OR IGNORE INTO frame_assets VALUES(?,?,?)", (frame, p, row["asset_id"]))
    for slot, h in enumerate(row["hits"], start):
        label = h["label"].strip()
        if not label:
            raise ValueError("标签为空")
        c.execute("INSERT OR IGNORE INTO tag_dictionary(label) VALUES(?)", (label,))
        payload = json.dumps(h, ensure_ascii=False, allow_nan=False, sort_keys=True)
        created = c.execute(
            """INSERT OR IGNORE INTO tag_evidence(frame,job,slot,label,policy,model,hit,created,automatic)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            (
                frame,
                job,
                slot,
                label,
                cfg.get("policy", ""),
                cfg.get("detector") or cfg.get("encoder") or "",
                payload,
                time.time(),
                int(eligible(cfg, label, h)),
            ),
        )
        if created.rowcount:
            aggregate(c, frame, p, label)
        elif (
            c.execute(
                "SELECT hit FROM tag_evidence WHERE job=? AND frame=? AND slot=?", (job, frame, slot)
            ).fetchone()[0]
            != payload
        ):
            raise ValueError("候选发生变化，请重新加载")
    return frame


def ingest(root, job, cfg, rows):
    if not project(cfg):
        return
    with db(root) as c:
        for row in rows:
            register(c, job, cfg, row)


def review(root, job, cfg, row, body):
    slot = body.get("slot")
    decision = body["decision"]
    manual = body.get("action") == "tag_frame"
    with db(root) as c:
        if manual:
            label = str(body.get("label") or "").strip()
            if not label or not label.isprintable() or len(label) > 50 or decision not in ("yes", ""):
                raise ValueError("请填写 1–50 字的标签")
            slot = -1 - int(hashlib.sha256(label.encode()).hexdigest()[:14], 16)
            existing = c.execute(
                "SELECT hit FROM tag_evidence e JOIN frames f ON f.id=e.frame "
                "WHERE e.job=? AND e.slot=? AND f.project=? AND f.path=? AND f.sha=?",
                (job,slot,project(cfg),row["path"],row["sha256"]),
            ).fetchone()
            hit = dict(label=label, manual=True)
            if existing:
                # Revisions must preserve the definition used at first review.
                original = json.loads(existing[0])
                if original.get("definition"):
                    hit["definition"] = original["definition"]
            else:
                if __package__:
                    from .gnd_taxonomy import identity
                else:
                    from gnd_taxonomy import identity
                definition = identity(label)
                if definition:
                    hit["definition"] = definition
            frame = register(
                c,
                job,
                dict(cfg, detector="manual"),
                dict(row, hits=[hit]),
                slot,
            )
        else:
            if (
                type(slot) != int
                or not 0 <= slot < len(row["hits"])
                or decision not in ("yes", "no", "")
            ):
                raise ValueError("无效目标或决定")
            graded = cfg.get("tsr_route") and row["hits"][slot].get("decision") in ("front", "review")
            if cfg.get("mode") != "object" or (cfg.get("target") and not graded):
                raise ValueError("此任务没有明确物体类别")
            frame = register(c, job, cfg, row)
        e = c.execute(
            "SELECT * FROM tag_evidence WHERE job=? AND frame=? AND slot=?", (job, frame, slot)
        ).fetchone()
        if (not manual or decision != "yes" or e["decision"]) and body.get("revision") != e["revision"]:
            raise ValueError("复核已更新，请重新加载")
        if decision == e["decision"]:
            return
        revision = c.execute(
            "INSERT INTO tag_reviews(evidence,decision,reason,created) VALUES(?,?,?,?)",
            (e["id"], decision, str(body.get("reason", "")).strip()[:200], time.time()),
        ).lastrowid
        c.execute(
            "UPDATE tag_evidence SET decision=?,revision=? WHERE id=?", (decision, revision, e["id"])
        )
        aggregate(c, frame, project(cfg), e["label"])


def decorate(root, job, cfg, rows):
    if not project(cfg) or not rows:
        return
    with db(root) as c:
        for row in rows:
            if not row.get("path"):
                continue
            for e in c.execute(
                """SELECT e.slot,e.label,e.decision,e.revision,t.state FROM frames f
            JOIN tag_evidence e ON f.id=e.frame JOIN asset_tags t ON t.frame=f.id AND t.label=e.label
            WHERE f.project=? AND f.path=? AND f.sha=? AND e.job=?""",
                (project(cfg), row["path"], row["sha256"], job),
            ):
                if e["slot"] < 0:
                    if e["decision"] == "yes":
                        row.setdefault("manual_tags", []).append(
                            dict(label=e["label"], revision=e["revision"])
                        )
                    continue
                row["hits"][e["slot"]].update(
                    review=e["decision"], revision=e["revision"], tag_state=e["state"]
                )


def search(root, p="", labels=(), state="human", before=0, limit=30):
    if state not in STATES or len(labels) > 16:
        raise ValueError("无效筛选")
    with db(root) as c:
        projects = [
            r[0] for r in c.execute("SELECT DISTINCT project FROM tag_statistics ORDER BY project")
        ]
        if not p and projects:
            p = projects[0]
        stats = [
            dict(r)
            for r in c.execute(
                "SELECT label,n,state FROM tag_statistics WHERE project=? AND n>0 ORDER BY n DESC", (p,)
            )
        ]
        args = [p, state, before or 9223372036854775807]
        sql = "SELECT DISTINCT t.frame FROM asset_tags t WHERE t.project=? AND t.state=? AND t.frame<?"
        for i, label in enumerate(dict.fromkeys(labels)):
            sql += (
                " AND t.label=?"
                if i == 0
                else " AND EXISTS(SELECT 1 FROM asset_tags s WHERE s.frame=t.frame AND s.label=? AND s.state=t.state)"
            )
            args.append(label)
        ids = [r[0] for r in c.execute(sql + " ORDER BY t.frame DESC LIMIT ?", args + [limit + 1])]
        items = []
        for fid in ids[:limit]:
            item = dict(c.execute("SELECT * FROM frames WHERE id=?", (fid,)).fetchone())
            asset = c.execute("SELECT asset_id FROM frame_assets WHERE frame=?", (fid,)).fetchone()
            if asset:
                item["asset_id"] = asset[0]
            tags = []
            for e in c.execute(
                """SELECT t.label,t.state,e.job,e.slot,e.policy,e.model,e.hit,e.revision,r.reason
                FROM asset_tags t JOIN tag_evidence e ON e.id=t.evidence
                LEFT JOIN tag_reviews r ON r.id=e.revision WHERE t.frame=? ORDER BY t.label""",
                (fid,),
            ):
                tags.append(dict(dict(e), hit=json.loads(e["hit"])))
            items.append(dict(item, tags=tags))
        return dict(
            ok=True,
            projects=projects,
            project=p,
            stats=stats,
            items=items,
            next=ids[limit - 1] if len(ids) > limit else 0,
        )


def source(root, fid):
    with db(root) as c:
        item = c.execute("SELECT path,sha FROM frames WHERE id=?", (int(fid),)).fetchone()
        if not item:
            raise ValueError("没有该帧")
        return item["path"], item["sha"]


def known(root, cfg, limit=2000):
    labels = cfg.get("labels") or []
    if not labels or not project(cfg) or not (root / "frame-tags.sqlite3").exists():
        return {}
    found = {}
    with db(root) as c:
        for state in ("human", "auto"):
            for label in labels:
                for r in c.execute(
                    """SELECT f.path,f.sha,e.hit,e.job FROM asset_tags t JOIN frames f ON f.id=t.frame
                    JOIN tag_evidence e ON e.id=t.evidence WHERE t.project=? AND t.state=? AND t.label=? AND e.slot>=0
                    ORDER BY t.frame DESC LIMIT ?""",
                    (project(cfg), state, label, limit),
                ):
                    found.setdefault((r["path"], r["sha"]), {}).setdefault(
                        label, dict(json.loads(r["hit"]), reused_from=r["job"], tag_origin=state)
                    )
    return found


def confirmed_for_paths(p, paths, root=None):
    """Join actual source frames only. Never propagate a clip tag across a sequence."""
    if root is None:
        import os

        root = Path(os.environ.get("FRAME_SCREEN_DIR", "/data/avsynth/state/frame_screen"))
    if not p or not (root / "frame-tags.sqlite3").exists():
        return {}
    with db(root) as c:
        found = {}
        for path in dict.fromkeys(map(str, paths)):
            rows = c.execute(
                """SELECT f.sha,t.label,t.state,e.job,e.policy,e.revision
                FROM frames f JOIN asset_tags t ON t.frame=f.id
                JOIN tag_evidence e ON e.id=t.evidence
                WHERE f.project=? AND f.path=? AND t.state IN ('human','auto')""",
                (p, path),
            ).fetchall()
            if not rows:
                continue
            try:
                if __package__:
                    from . import source_frames
                else:
                    import source_frames
                sha = hashlib.sha256(source_frames.read_bytes(path)).hexdigest()
            except (OSError, ValueError, RuntimeError):
                continue
            current = [dict(r) for r in rows if r["sha"] == sha]
            if current:
                found[path] = current
        return found


def history(root, fid):
    with db(root) as c:
        return [
            dict(e)
            for e in c.execute(
                """SELECT e.label,e.job,e.slot,e.policy,r.decision,r.reason,r.created,r.id
            FROM tag_evidence e JOIN tag_reviews r ON r.evidence=e.id
            WHERE e.frame=? ORDER BY r.id DESC LIMIT 100""",
                (int(fid),),
            )
        ]


def target_key(hit):
    return (hit["label"], bool(hit.get("region")), tuple(hit.get("box", ())))


def nearby(a, b):
    """Only allow slight detector jitter on localized boxes, never scene regions."""
    if a[:2] != b[:2] or a[1] or len(a[2]) != 4 or len(b[2]) != 4:
        return False
    x, y, u, v = a[2]
    l, t, r, d = b[2]
    if min(u-x, v-y, r-l, d-t) < 12:
        return False
    intersection = max(0, min(u,r)-max(x,l)) * max(0, min(v,d)-max(y,t))
    union = (u-x)*(v-y) + (r-l)*(d-t) - intersection
    return intersection >= 0.85 * union


def rejected(hit, decisions):
    key = target_key(hit)
    if key in decisions:
        return decisions[key] == "no"
    # Disagreement between nearby reviews is ambiguous. Keep it for inspection.
    return {vote for other, vote in decisions.items() if nearby(key, other)} == {"no"}


def batch_reviews(c, cfg, items):
    """Read all current decisions for a decoded batch, regardless of ranking depth."""
    known = [{} for _ in items]
    decisions = [{} for _ in items]
    if c is None or not items:
        return known, decisions
    # Direct video decoding defers JPEG encoding. Only pay for a digest if
    # this project has a stored frame at the same path. Still verify content.
    raw = [(im, meta) for im, meta in items if meta.get("raw_video") and not meta.get("sha256")]
    if raw:
        from bump_stream import delivery_digest
        paths = [str(meta["path"]) for _, meta in raw]
        slots = ",".join("?" for _ in paths)
        stored = {row[0] for row in c.execute(
            f"SELECT path FROM frames WHERE project=? AND path IN ({slots})",
            [project(cfg), *paths])}
        for im, meta in raw:
            if str(meta["path"]) in stored:
                meta["sha256"] = delivery_digest(im)
    keys = [(str(meta["path"]), meta["sha256"]) for _, meta in items]
    values = ",".join("(?,?,?)" for _ in keys)
    args = [v for i, (path, sha) in enumerate(keys) for v in (i, path, sha)]
    sql = f"""WITH batch(idx,path,sha) AS (VALUES {values})
        SELECT b.idx,e.job,e.hit,e.decision,t.state,t.evidence,e.id,e.label
        FROM batch b CROSS JOIN frames f ON f.project=? AND f.path=b.path AND f.sha=b.sha
        JOIN tag_evidence e ON e.frame=f.id
        JOIN asset_tags t ON t.frame=e.frame AND t.label=e.label
        WHERE e.slot>=0 AND (e.decision!='' OR (t.state='auto' AND t.evidence=e.id))
        ORDER BY e.revision DESC,e.id DESC"""
    for row in c.execute(sql, args + [project(cfg)]):
        i = row["idx"]
        hit = json.loads(row["hit"])
        if row["decision"]:
            decisions[i].setdefault(target_key(hit), row["decision"])
        # Return each distinct confirmed target, even when several share a label.
        if row["label"] not in cfg["labels"]:
            continue
        key = target_key(hit)
        if (row["decision"] == "yes" and decisions[i][key] == "yes") or (
            row["label"] != "减速带" and row["state"] == "auto" and row["id"] == row["evidence"]
        ):
            known[i].setdefault(key, dict(hit, reused_from=row["job"], tag_origin=row["state"]))
    return known, decisions


def filter_rejected(root, cfg, items, matches):
    if not (root / "frame-tags.sqlite3").exists() or not any(matches):
        return
    with db(root) as c:
        _, reviews = batch_reviews(c, cfg, items)
    for hits, decisions in zip(matches, reviews):
        hits[:] = [h for h in hits if not rejected(h, decisions)]
