"""Immutable rear-sign review manifests. No detector inputs or training labels."""
from collections import defaultdict
from contextlib import closing
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import tempfile


VERSION = "tsr-global-4.0-rc2.1"
POOL_TYPE = "tsr-back-review"


def is_back_pool(data):
    # Also protect the earlier RO_BACK sidecar, which predates pool_type.
    return (data.get("pool_type") == POOL_TYPE or
            bool(data.get("review_only") and re.match(r"^[A-Z]{2}_BACK_", str(data.get("pool_id", "")))))


def _encode(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf8")


def _box(box, w, h):
    if (len(box) != 4 or not all(type(n) in (int, float) and math.isfinite(n) for n in box)
            or not 0 <= box[0] < box[2] <= w or not 0 <= box[1] < box[3] <= h):
        raise ValueError("Invalid sign coordinates")
    return tuple(box)


def _overlap(a, b):
    x, y, r, t = a
    l, u, s, v = b
    common = max(0, min(r,s)-max(x,l))*max(0, min(t,v)-max(y,u))
    return common / ((r-x)*(t-y) + (s-l)*(v-u) - common)


def _human(folder, job):
    """Never reuse an old frame index against the reordered V4 proposals."""
    protected = defaultdict(set)
    if folder is None:
        return set(), protected
    folder = Path(folder)
    if folder.name != job or not folder.is_dir():
        raise ValueError("Wrong review job")
    excluded = folder / "excluded.json"
    rejected = set(json.loads(excluded.read_bytes())) if excluded.exists() else set()
    source = folder / "rows.json"
    if source.is_file():
        for row in json.loads(source.read_bytes()):
            for hit in row["hits"]:
                if hit.get("manual_label") or hit.get("manual_reclassified"):
                    protected[row["sha256"]].add(tuple(hit["box"]))
    db = folder / "tsr-human.sqlite3"
    if db.is_file():
        with closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True)) as conn:
            conn.execute("BEGIN")
            if dict(conn.execute("SELECT k,v FROM info")).get("job") != job:
                raise ValueError("Wrong human annotation snapshot")
            for sha,idx,data in conn.execute(
                    "SELECT sha,idx,data FROM votes JOIN work USING(sha) WHERE answer!='back'"):
                frame = json.loads(data)
                if frame["sha"] != sha or not 0 <= idx < len(frame["items"]):
                    raise ValueError("Stale annotation index")
                protected[sha].add(tuple(frame["items"][idx]["box"]))
    return rejected, protected


def _identity(pool):
    body = {k:v for k,v in pool.items() if k != "pool_id"}
    return pool["country"]+"_BACK_"+hashlib.sha256(_encode(body)).hexdigest()[:32]


def build_pool(rows, *, job, country, release, folder=None):
    """Group complete, per-frame decisions by source hash; no writes to source tasks."""
    if not job or not re.fullmatch("[A-Z]{2}",country) or not re.fullmatch("[a-f0-9]{64}",release):
        raise ValueError("Missing job, country or release")
    rejected, protected = _human(folder, job)
    grouped = {}
    proposals = defaultdict(list)
    for row in rows:
        sha = row["sha256"]
        if not re.fullmatch("[a-f0-9]{64}",sha):
            raise ValueError("Invalid frame identity")
        if sha in rejected:
            continue
        w,h = row["width"], row["height"]
        path = str(row["path"])
        if not path or row.get("country",country) != country:
            raise ValueError("Missing source or mismatched country")
        item = grouped.setdefault(sha,dict(width=w,height=h,paths=set()))
        if (w,h) != (item["width"],item["height"]):
            raise ValueError("Source dimensions differ")
        item["paths"].add(path)
        for idx,hit in enumerate(row["hits"]):
            box = _box(hit["box"],w,h)
            if hit.get("country",country) != country or hit.get("tsr_release",release) != release:
                raise ValueError("Country or release mismatch")
            if hit.get("decision") == "back" and hit.get("sign_policy") != VERSION:
                raise ValueError("Unpinned back decision")
            if (hit.get("decision") != "back" or hit.get("fine_code") != "Other"
                    or hit.get("simulation_only") is not True or hit.get("expanded")
                    or hit.get("human_answer") not in (None,"back")
                    or hit.get("manual_label") or hit.get("manual_reclassified")):
                protected[sha].add(box)
                continue
            raw = _box(hit.get("detector_box",box),w,h)
            slot = dict(box=list(box),detector_box=list(raw),source_index=hit.get("source_index",idx),
                        source_path=path,label="Other",fine_code="Other",fine_id=0,
                        decision="back",subtype="back",review_only=True,simulation_only=True,
                        training_eligible=False,engine=VERSION,confidence=hit.get("score",0.))
            proposals[sha].append(slot)
    items = []
    for sha,candidates in sorted(proposals.items()):
        item = grouped[sha]
        paths = sorted(item["paths"])
        safe = {_box(b,item["width"],item["height"]) for b in protected[sha]}
        slots = []
        for slot in sorted(candidates,key=lambda x:(-x["confidence"],x["box"],x["source_path"],x["source_index"])):
            if any(max(_overlap(slot["box"],b),_overlap(slot["detector_box"],b)) >= .5 for b in safe):
                continue
            if not any(_overlap(slot["box"],old["box"]) >= .8 for old in slots):
                slots.append(slot)
        if slots:
            items.append(dict(path=paths[0],paths=paths,sha256=sha,width=item["width"],height=item["height"],
                              boxes=slots,protected=[list(b) for b in sorted(safe)]))
    pool = dict(pool_type=POOL_TYPE,module="TSR",country=country,source_job=job,
                name=country+" · Other · 标牌背面仿真复核",state="review",subtype="back",
                revision=dict(version=VERSION,job=job,release=release),review_only=True,
                training_eligible=False,simulation_only=True,items=items,count=len(items),
                frame_count=len(items),box_count=sum(len(row["boxes"]) for row in items))
    pool["pool_id"] = _identity(pool)
    return pool


def publish(pool, directory):
    """Publish once. Replaying a job must not overwrite an edited review manifest."""
    if (pool.get("pool_type") != POOL_TYPE or pool.get("review_only") is not True
            or pool.get("training_eligible") is not False or not pool.get("items")
            or "frames" in pool or not re.fullmatch("[A-Z]{2}",pool["country"])
            or pool.get("pool_id") != _identity(pool)):
        raise ValueError("Invalid or empty back review pool")
    directory = Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    path = directory/(pool["pool_id"]+".json")
    data = _encode(pool)
    with tempfile.NamedTemporaryFile(dir=directory,delete=False) as stream:
        tmp=Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.link(tmp,path)
    except FileExistsError:
        if path.read_bytes()!=data:
            raise ValueError("Existing back review pool has changed")
    finally:
        tmp.unlink(missing_ok=True)
    return path
