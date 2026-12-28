"""Local centers API. Only the host supplies the isolated storage root."""
import json
import re
import sqlite3
from contextlib import closing
from dataclasses import asdict, fields
from datetime import date
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from dashboard.center_manifest import Candidate, Requirement, freeze


def _inventory(root):
    from dashboard.center_inventory import load_inventory
    return load_inventory(root)


_SCHEMA = """
CREATE TABLE IF NOT EXISTS requirements(
    id TEXT PRIMARY KEY, business_key TEXT UNIQUE NOT NULL, payload TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1, manifest_id TEXT);
CREATE TABLE IF NOT EXISTS inventory_state(
    rid TEXT PRIMARY KEY, fingerprint TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS selections(
    rid TEXT, item TEXT, object_id TEXT, PRIMARY KEY(rid,item));
CREATE TABLE IF NOT EXISTS reviews(
    seq INTEGER PRIMARY KEY, rid TEXT, item TEXT, object_id TEXT,
    review_id TEXT UNIQUE, version INTEGER, decision TEXT, reviewer TEXT, note TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE INDEX IF NOT EXISTS review_history ON reviews(rid,seq);
CREATE TABLE IF NOT EXISTS manifests(
    rid TEXT, manifest_id TEXT, version INTEGER, quota TEXT, snapshot TEXT,
    PRIMARY KEY(rid,manifest_id));
"""
_ROUTE = re.compile(r"/api/centers/requirements(?:/([\w-]+)(?:/(select|review|freeze|manifests/([\w-]+)))?)?")
_FIELDS = tuple(f.name for f in fields(Candidate))


class StaleVersion(Exception):
    pass


class Error(Exception):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def _require(condition, message="请求字段或格式错误"):
    if not condition:
        raise Error(400, message)


def _json(value):
    return json.dumps(value, sort_keys=True, allow_nan=False)


def _create(db, body):
    _require(body.keys() == {"requirement"} and isinstance(body["requirement"], dict))
    try:
        line = Requirement(**body["requirement"])
        _require(date.fromisoformat(line.deadline).isoformat() == line.deadline)
    except (TypeError, ValueError):
        raise Error(400, "需求字段或日期无效") from None
    key = _json([line.project, line.demand_id, line.revision, line.line_id])
    payload = _json(asdict(line))
    row = db.execute("SELECT * FROM requirements WHERE business_key=?", (key,)).fetchone()
    if row:
        if row["payload"] != payload:
            raise Error(409, "同一业务键的需求内容冲突")
        return row["id"]
    rid = uuid4().hex
    db.execute("INSERT INTO requirements(id,business_key,payload,version) VALUES(?,?,?,0)",
               (rid, key, payload))
    return rid


def _candidate(item):
    return Candidate(**{key: item[key] for key in _FIELDS})


def _sync_inventory(db, row, line, inventory):
    """Record one inventory observation under the same lock as the version check."""
    rid = row["id"]
    matched = {i["id"]: i for i in inventory
               if all(i[k] == getattr(line, k) for k in ("country", "target", "scene"))}
    fingerprint = sha256(_json(matched).encode()).hexdigest()
    state = db.execute("SELECT fingerprint FROM inventory_state WHERE rid=?", (rid,)).fetchone()
    if state and state[0] == fingerprint:
        return row["version"], matched

    # Legacy selections lack a content binding. Never infer one from today's inventory.
    stale = [(rid, key) for key, oid in db.execute(
        "SELECT item,object_id FROM selections WHERE rid=?", (rid,))
        if key not in matched or oid != _candidate(matched[key]).object_id]
    db.executemany("DELETE FROM selections WHERE rid=? AND item=?", stale)
    db.execute("INSERT OR REPLACE INTO inventory_state VALUES(?,?)", (rid, fingerprint))
    # New requirements start at zero inside the creation transaction only.
    db.execute("UPDATE requirements SET version=version+1 WHERE id=?", (rid,))
    return row["version"] + 1, matched


def _items(db, rid, matched):
    selected = {r[0] for r in db.execute("SELECT item FROM selections WHERE rid=?", (rid,))}
    history = {(r["item"], r["object_id"]): r for r in db.execute(
        "SELECT * FROM reviews WHERE rid=? ORDER BY seq", (rid,))}
    items = {}
    for key, raw in matched.items():
        review = history.get((key, _candidate(raw).object_id))
        items[key] = dict(raw, selected=key in selected,
                          decision=review["decision"] if review else "pending",
                          review_id=review["review_id"] if review else "pending")
    return items


def _estimate(line, items):
    candidates = []
    by_identity = {}
    for item in items.values():
        item["included"] = False
        if not item["selected"]:
            item["reason"] = "not_selected"
        elif not item["eligible"]:
            item["reason"] = "ineligible"
        else:
            candidate = _candidate(item)
            candidates.append(candidate)
            by_identity[id(candidate)] = item
    result = freeze(line, candidates)
    for candidate, reason in result.excluded:
        by_identity[id(candidate)]["reason"] = reason
    included = [by_identity[id(c)] for c in result.included]
    for item in included:
        item.update(included=True, reason=None)
    return asdict(result.quota), included


def _change(db, rid, version, action, body, items):
    keys = {"version", "ids"}
    if action == "review":
        keys.update(("decision", "reviewer", "note"))
    _require(body.keys() == keys and isinstance(body["ids"], list))
    _require(all(isinstance(k, str) and k in items for k in body["ids"]), "候选不存在或超出需求范围")
    ids = list(dict.fromkeys(body["ids"]))
    if action == "select":
        db.execute("DELETE FROM selections WHERE rid=?", (rid,))
        db.executemany("INSERT INTO selections(rid,item,object_id) VALUES(?,?,?)",
                       ((rid, k, _candidate(items[k]).object_id) for k in ids))
        selected = set(ids)
        for key, item in items.items():
            item["selected"] = key in selected
        return
    decision, reviewer = body["decision"], body["reviewer"]
    _require(ids and decision in ("approved", "rejected", "withdrawn")
             and isinstance(reviewer, str) and reviewer.strip() and isinstance(body["note"], str),
             "复核信息不完整或决定无效")
    for key in ids:
        item = items[key]
        _require(item["selected"], "只能复核已选条目")
        if decision == "approved":
            _require(item["eligible"] and item["readable"], "不能批准不合格或不可读的图片")
        review_id = uuid4().hex
        db.execute("""INSERT INTO reviews
            (rid,item,object_id,review_id,version,decision,reviewer,note)
            VALUES(?,?,?,?,?,?,?,?)""", (rid, key, _candidate(item).object_id,
                                          review_id, version, decision, reviewer, body["note"]))
        item.update(decision=decision, review_id=review_id)


def _snapshot(db, rid, version, line, quota, included):
    _require(included, "没有可冻结的合格图片")
    # Re-reviewing identical content preserves the original frozen audit references.
    content = sorted((i["id"], _candidate(i).object_id) for i in included)
    mid = "manifest_" + sha256(_json([rid, content]).encode()).hexdigest()
    snapshot = dict(ok=True, manifest_id=mid, requirement=asdict(line),
                    quota=quota, items=included, training_eligible=False)
    db.execute("""INSERT INTO manifests VALUES(?,?,?,?,?)
                  ON CONFLICT(rid,manifest_id) DO NOTHING""",
               (rid, mid, version, _json(quota), _json(snapshot)))
    return mid


def _view(db, row, inventory, action=None, body=None, summary=False):
    rid, mid = row["id"], row["manifest_id"]
    line = Requirement(**json.loads(row["payload"]))
    version, matched = _sync_inventory(db, row, line, inventory)
    if action and body["version"] != version:
        # Persist the observed change even when the submitted operation is stale.
        raise StaleVersion()
    items = _items(db, rid, matched)
    if action in ("select", "review"):
        _change(db, rid, version + 1, action, body, items)
    quota, included = _estimate(line, items)
    if action == "freeze":
        _require(body.keys() == {"version"})
        mid = _snapshot(db, rid, version + 1, line, quota, included)
    if action:
        version += 1
        db.execute("UPDATE requirements SET version=?,manifest_id=? WHERE id=?", (version, mid, rid))
    result = dict(id=rid, version=version, manifest_id=mid, requirement=asdict(line), quota=quota,
                  selected_count=sum(i["selected"] for i in items.values()),
                  approved_count=sum(i["selected"] and i["decision"] == "approved"
                                     for i in items.values()))
    if not summary:
        manifests = [dict(manifest_id=m, version=v, quota=json.loads(q)) for m, v, q in
                     db.execute("""SELECT manifest_id,version,quota FROM manifests
                                   WHERE rid=? ORDER BY version DESC""", (rid,))]
        result.update(ok=True, items=list(items.values()), manifests=manifests)
    return result


def _handle(db, root, method, route, body):
    rid, action, mid = route.groups()
    if mid:
        row = db.execute("SELECT snapshot FROM manifests WHERE rid=? AND manifest_id=?",
                         (rid, mid)).fetchone()
        if not row:
            raise Error(404, "清单不存在")
        return json.loads(row[0])
    if not rid:
        if method == "GET":
            inventory = _inventory(root)
            return dict(ok=True, items=[_view(db, r, inventory, summary=True) for r in
                                        db.execute("SELECT * FROM requirements ORDER BY rowid DESC").fetchall()])
        rid = _create(db, body)
    row = db.execute("SELECT * FROM requirements WHERE id=?", (rid,)).fetchone()
    if not row:
        raise Error(404, "需求不存在")
    if action:
        _require(type(body.get("version")) is int, "需要整数版本号")
        if body["version"] != row["version"]:
            raise Error(409, "需求版本已变化，请刷新后重试")
    return _view(db, row, _inventory(root), action, body)


def dispatch(root: Path, method: str, path: str, query: dict[str, str], body: dict) -> tuple[int, dict]:
    try:
        route = _ROUTE.fullmatch(path)
        if not route:
            raise Error(404, "接口不存在")
        rid, action, mid = route.groups()
        if method not in ("GET", "POST") or (rid and (method == "POST") != bool(action and not mid)):
            raise Error(405, "请求方法不支持")
        _require(not query and isinstance(body, dict) and (method == "POST" or not body))
        root.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(root / "centers.sqlite3")) as db:
            db.row_factory = sqlite3.Row
            db.executescript(_SCHEMA)
            with db:
                # GET may advance the inventory version too.
                db.execute("BEGIN IMMEDIATE")
                if "object_id" not in {r["name"] for r in db.execute("PRAGMA table_info(selections)")}:
                    db.execute("ALTER TABLE selections ADD COLUMN object_id TEXT")
                try:
                    return 200, _handle(db, root, method, route, body)
                except StaleVersion:
                    return 409, dict(ok=False, error="库存已变化，请刷新详情后重新选择。")
    except Error as exc:
        return exc.status, dict(ok=False, error=str(exc))
    except ValueError:
        return 400, dict(ok=False, error="库存或输入数据无效")
    except (OSError, sqlite3.Error):
        return 500, dict(ok=False, error="本地存储读写失败")
