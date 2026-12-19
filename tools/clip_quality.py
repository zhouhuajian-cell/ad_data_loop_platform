"""Preview current evidence read-only; --apply updates only the derived quality index."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
import time
import zlib

import clip_flow as flow


def shadow(c, ids, segmenter):
    for uid in dict.fromkeys(ids):
        row=c.execute("""SELECT e.* FROM evidence_records e JOIN clips c USING(id)
            WHERE e.id=? AND c.active=1 AND c.src_hash=e.source_hash AND e.context IS NOT NULL""",(uid,)).fetchone()
        if not row:
            raise ValueError("缺少有效上下文证据: "+uid)
        stored=json.loads(zlib.decompress(row["evidence"]))
        context=json.loads(zlib.decompress(row["context"]))
        before=json.loads(row["confirmed"])
        result=flow.quality.inspect_context(segmenter,stored["detection"],context,before)
        after=dict(before)
        for dim,labels in result["proposals"].items():
            if dim not in stored["summary"].get("manual",{}) and not before.get(dim):
                after[dim]=labels
        yield dict(id=uid,revision=flow.evidence_revision(row),before=before,after=after,**result)


def evaluate(c, truth):
    """Score only independently annotated, exhaustive dimensions against frozen revisions."""
    totals={d:Counter() for d in flow.DIM_GROUPS}
    seen=set()
    for entry in truth:
        uid=entry["id"]
        if entry.get("blind") is not True or uid in seen:
            raise ValueError("需要唯一、独立盲标的 Clip")
        seen.add(uid)
        ev=flow.evidence_detail(c,uid)
        if not ev or ev["revision"]!=entry["revision"]:
            raise ValueError("真值对应证据已失效")
        for dim,labels in entry["labels"].items():
            if dim not in totals or not isinstance(labels,list) or not all(isinstance(v,str) and v.strip() and v!="unknown" for v in labels):
                raise ValueError("真值维度或标签无效")
            decision=ev["quality"][dim]
            if decision["manual"]:
                raise ValueError("禁止用人工覆盖后的结论评估自动判定")
            actual=set(labels)
            pred=set(decision["verified"]) if decision["state"]=="verified" else set()
            totals[dim].update(samples=1,tp=len(pred & actual),predicted=len(pred),actual=len(actual))
    return {d:dict(samples=s["samples"],precision=s["tp"]/s["predicted"] if s["predicted"] else None,
                   recall=s["tp"]/s["actual"] if s["actual"] else None) for d,s in totals.items()}


def run(c, apply=False, limit=None, delay=.1):
    started = time.monotonic()
    stats = {dim: Counter(dict.fromkeys(flow.quality.STATES, 0)) for dim in flow.DIM_GROUPS}
    predicate = ""
    args = []
    if apply:
        predicate = """ AND NOT EXISTS (SELECT 1 FROM clip_quality k WHERE k.id=e.id
            AND k.dim='time' AND k.version=? AND k.src=e.source_hash AND k.updated=e.updated)"""
        args.append(flow.quality.QUALITY_VERSION)
    ids = c.execute("""SELECT e.id FROM evidence_records e JOIN clips c USING(id)
        WHERE c.active=1 AND e.source_hash=c.src_hash""" + predicate + " ORDER BY e.id LIMIT ?",
        args + [limit if limit is not None else -1]).fetchall()
    for index, (uid,) in enumerate(ids, 1):
        if apply:
            with c:
                c.execute("BEGIN IMMEDIATE")
                decisions = flow.refresh_quality(c, uid)
        else:
            row = c.execute("""SELECT e.*,c.tags FROM evidence_records e JOIN clips c USING(id)
                WHERE e.id=? AND c.active=1 AND c.src_hash=e.source_hash""", (uid,)).fetchone()
            decisions = flow.derive_quality(row)
        for dim, item in decisions.items():
            s = stats[dim]
            s[item["state"]] += 1
            s["dual"] += item["dual"]
            s["old_match"] += item["old_match"]
            s["unconfirmed"] += bool(item["pending"])
            s["manual"] += item["manual"]
        if apply and index % 20 == 0:
            print(json.dumps(dict(done=index, total=len(ids), seconds=round(time.monotonic()-started, 2))), flush=True)
            time.sleep(delay)
    return dict(version=flow.quality.QUALITY_VERSION, applied=apply, records=len(ids),
                seconds=round(time.monotonic()-started, 2), dimensions=stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=flow.ROOT / "clips.db")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--shadow", nargs="+", metavar="CLIP_ID", help="Read-only five-frame geometry comparison")
    parser.add_argument("--truth", type=Path, help="Blind JSON array: id, revision, blind=true, labels={dimension:[values]}")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--delay", type=float, default=.1)
    opts = parser.parse_args()
    if opts.shadow and (opts.apply or opts.truth or opts.limit):
        parser.error("--shadow is read-only and requires explicit Clip IDs only")
    if opts.delay < 0 or opts.limit is not None and opts.limit < 1:
        parser.error("invalid delay or limit")
    mode = "rw" if opts.apply else "ro"
    conn = sqlite3.connect(opts.db.resolve().as_uri()+"?mode="+mode, uri=True, timeout=8)
    conn.row_factory = sqlite3.Row
    if opts.shadow:
        import fcntl
        with open("/data/render_hybrid/.objtask.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            for result in shadow(conn,opts.shadow,flow.quality.RoadVerifier()):
                print(json.dumps(result,ensure_ascii=False),flush=True)
        raise SystemExit(0)
    metrics=evaluate(conn,json.loads(opts.truth.read_text(encoding="utf-8")) if opts.truth else [])
    print(json.dumps(dict(run(conn, opts.apply, opts.limit, opts.delay),metrics=metrics), ensure_ascii=False))
