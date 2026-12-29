"""Read-only RO P1 yield comparison. No image or engine dependencies."""
import argparse
import hashlib
import json
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

P0 = Path("/data/tsr_p0_runs/ro-890de4a3-20261229/RO-890de4a3")
GEOMETRY = "face_geometry_unverified"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path, digest=None):
    raw = path.read_bytes()
    if digest is not None:
        require(hashlib.sha256(raw).hexdigest() == digest, "metadata digest mismatch")
    return json.loads(raw)


def ledger(folder, job, trace=None):
    path = folder / "queue.db"
    wal = folder / "queue.db-wal"
    require(not wal.exists() or not wal.stat().st_size, "need checkpointed queue")
    rows = {}
    sql = "SELECT fid,frame,state,result FROM items WHERE job=? ORDER BY seq"
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        for fid, frame, state, result in db.execute(sql, (job["job_id"],)):
            require(state == "done" and fid not in rows, "unfinished or duplicate item")
            f, r = json.loads(frame), json.loads(result)
            require(fid == f["frame_id"] == r["frame_id"], "frame mismatch")
            if trace is not None:
                t = trace[fid]
                canonical = json.dumps(r, sort_keys=True, ensure_ascii=False,
                                       allow_nan=False, separators=(",", ":")).encode()
                require(t["ledger_sha256"] == hashlib.sha256(canonical).hexdigest()
                        and t["final"] == r["reason"] and t["status"] == r["status"],
                        "P0 trace drift")
            targets = {x["target_id"]: x for x in f["targets"]}
            rec = r.get("record", {})
            objects = rec.get("objects", [])
            ids = {o["target_id"] for o in objects}
            require(r["status"] in ("passed", "failed") and
                    (r["status"] == "passed") == bool(objects) == r["attempts"][-1]["passed"]
                    and len(ids) == len(objects) and len(targets) == len(f["targets"])
                    and all(targets[i]["usable"] for i in ids), "invalid terminal result")
            if objects:
                require(rec["frame"] == f and objects == r["attempts"][-1]["objects"],
                        "winner drift")
            rows[fid] = dict(targets=targets, objects=objects, reason=r["reason"],
                             batch=r["batch_id"], image=rec.get("image_sha256"),
                             mode=r["attempts"][-1].get("mode", "baseline"))
    require(len(rows) == job["candidates"] > 0, "queue size mismatch")
    return rows


def package_ids(folder, rows):
    m = read(folder / "manifest.json", folder.name)
    require(m["mode"] == "prelabel" and m["country"] == "RO", "wrong package")
    ids = set()
    total = 0
    for entry in m["frames"]:
        fid = entry["frame_id"]
        require(re.fullmatch("[0-9a-f]{64}", fid) and fid in rows and fid not in ids,
                "unknown or duplicate package frame")
        ann = read(folder / (fid + ".json"), entry["json_sha256"])
        rec = ann["record"]
        objects = rows[fid]["objects"]
        require(objects and rec["frame"]["frame_id"] == fid
                and rec["image_sha256"] == entry["image_sha256"] == rows[fid]["image"]
                and rec["objects"] == objects and entry["object_count"] == len(objects)
                and ann["objects"] == [dict(o, synthetic=True) for o in objects],
                "package winner mismatch")
        total += len(objects)
        ids.add(fid)
    require(len(ids) == m["frame_count"] and total == m["object_count"], "package totals")
    return ids


def evidence(values):
    known = [v for v in values if v is not None]
    return dict(n=len(known), missing=len(values)-len(known),
                minimum=min(known, default=None), mean=sum(known)/len(known) if known else None)


def compare(root, package, p0=P0, additions=None, rescue_attempts=None):
    job, base = read(root / "job.json"), read(p0 / "job.json")
    valid = job["valid"]
    require(valid > 0 and job["country"] == "RO" and all(
        job[k] == base[k] for k in ("valid", "country", "source_job")), "cohort mismatch")
    trace = read(p0 / "frame-trace.json")
    old = ledger(p0, base, {t["frame_id"]: t for t in trace})
    new = ledger(root, job)
    sel = read(root / "selection.json")
    require(len(trace) == len(old) and sel.keys() == new.keys(), "selection or trace size")
    if additions:
        for fid,(row,proposal) in additions.items():
            rec=row["record"]
            require(row["status"]=="passed" and rec["frame"]["frame_id"]==fid and
                    rec["objects"]==row["attempts"][-1]["objects"],"recovery drift")
            new[fid]=dict(targets={t["target_id"]:t for t in rec["frame"]["targets"]},
                          objects=rec["objects"],reason="ok",batch=row["batch_id"],
                          image=rec["image_sha256"],mode=row["attempts"][-1]["mode"])
            sel[fid]=proposal
    for fid,r in (rescue_attempts or {}).items():
        if r["status"]=="passed":
            require(fid in new and new[fid]["objects"],"missing rescue winner")
            continue
        require(fid in old and old[fid]["reason"]==GEOMETRY,"rescue on unrelated frame")
        if fid in new:
            require(not new[fid]["objects"],"overrode success")
            new[fid]["reason"]=r["reason"]
        else:
            new[fid]=dict(targets=old[fid]["targets"],objects=[],reason=r["reason"],batch=r["batch_id"],
                          image=None,mode="outer")
            sel[fid]=dict(stage="candidate",p0_reason=GEOMETRY,targets={})
    for fid, s in sel.items():
        require((fid in old) == (s["stage"] == "candidate") and
                s["p0_reason"] == (old[fid]["reason"] if fid in old else s["stage"]),
                "source drift")
        for tid, option in s["targets"].items():
            target = new[fid]["targets"][tid]
            require(target["usable"] and (fid not in old or
                    old[fid]["targets"][tid]["shape"] == option["orig"]), "option drift")
    side = {}
    for name in ("screen.json", "tracks.json"):
        path = root.parent / name
        side[name] = read(path, job.get("bindings", {}).get(name)) if path.exists() else {}
    screen, tracks = side["screen.json"], side["tracks.json"]
    prior = {f for f in old if old[f]["objects"]}
    passed = {f for f in new if new[f]["objects"]}
    final = package_ids(package, new)
    geo = {f for f in old if old[f]["reason"] == GEOMETRY}

    def per_k(n):
        return round(1000*n/valid, 4)

    def profile(rows, ids):
        mats, shapes, changes, modes, links = (Counter() for _ in range(5))
        source, confidence, fit = [], [], []
        for fid in sorted(ids):
            row = rows[fid]
            modes[row["mode"]] += 1
            for obj in row["objects"]:
                tid = obj["target_id"]
                t = row["targets"][tid]
                option = sel.get(fid, {}).get("targets", {}).get(tid, {})
                if rows is new:
                    require(option, "winner outside selection")
                track = option.get("track", tracks.get(tid, {}))
                if track and track.get("reason") != "reserved":
                    links[track["track_id"]] += 1
                require(obj["shape"] == t["shape"], "winner shape drift")
                mats[obj["material"]] += 1
                shapes[obj["shape"]] += 1
                orig = option["orig"] if rows is new else t["shape"]
                changes[orig + "->" + obj["shape"]] += 1
                source.append(t["score"])
                confidence.append(obj.get("rc10m_check", {}).get("confidence"))
                g = screen.get(tid, {})
                require(not g or g["frame_id"] == fid, "screen drift")
                fit.append((g.get("geometry") or {}).get("confidence"))
        n = len(source)
        return dict(frames=len(ids), edits=n, frames_per_1000=per_k(len(ids)),
                    edits_per_1000=per_k(n), shapes=shapes, transitions=changes, modes=modes,
                    materials=mats, top1_share=max(mats.values())/n if n else None,
                    hhi=sum((v/n)**2 for v in mats.values()) if n else None,
                    tracks=len(links), repeated_tracks=sum(v > 1 for v in links.values()),
                    extra_edits=sum(links.values())-len(links), untracked=n-sum(links.values()),
                    source_score=evidence(source), rc10m=evidence(confidence), fit=evidence(fit))

    def targets(rows, ids):
        return {(f, o["target_id"]) for f in ids for o in rows[f]["objects"]}

    before = targets(old, prior)

    usable = {(f, tid) for f in geo for tid, t in old[f]["targets"].items() if t["usable"]}
    selected = {(f, tid) for f in geo & sel.keys() for tid in sel[f]["targets"]}

    def delta(ids):
        after = targets(new, ids)
        recovered = after & usable
        same = {f for f, _ in recovered}
        other = {(f, tid) for f, tid in after - usable if f in geo}
        return dict(total=profile(new, ids), gained=profile(new, ids-prior),
                    retained=len(prior & ids), lost=len(prior-ids),
                    retained_changed_image=sum(old[f]["image"] != new[f]["image"] for f in prior & ids),
                    net_frames=len(ids)-len(prior), net_per_1000=per_k(len(ids)-len(prior)),
                    gained_targets=len(after-before), lost_targets=len(before-after),
                    geometry_same_targets=len(recovered), geometry_other_targets=len(other),
                    geometry_mixed_frames=len(same & {f for f, _ in other}),
                    net_edits=len(after)-len(before), geometry_same=profile(new, same),
                    geometry_other_only=profile(new, (geo & ids)-same))

    def breakdown(groups):
        return {key: dict(inputs=len(group), p0=len(group & prior), selected=len(group & new.keys()),
                          passed=len(group & passed), packaged=len(group & final),
                          gained=len((group & final)-prior), lost=len((group & prior)-final),
                          passed_edits=len(targets(new, group & passed)),
                          packaged_edits=len(targets(new, group & final)))
                for key, group in groups.items()}

    sources, batches = defaultdict(set), defaultdict(set)
    for f, row in old.items():
        sources[row["reason"]].add(f)
    for f, row in new.items():
        batches[row["batch"]].add(f)
        if f not in old:
            sources[sel[f]["stage"]].add(f)
    return dict(valid=valid, p0=profile(old, prior), passed=delta(passed), package=delta(final),
                sources=breakdown(sources), batches=breakdown(batches),
                geometry_usable_targets=len(usable), geometry_selected_usable=len(selected & usable),
                geometry_selected_other=len(selected - usable),
                geometry_inputs=len(geo), geometry_unselected=len(geo-new.keys()),
                geometry_failed=Counter(new[f]["reason"] for f in (geo & new.keys())-passed),
                regressions=Counter(new[f]["reason"] if f in new else "unselected"
                                    for f in prior-passed),
                excluded_after_pass=profile(new, passed-final))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("package", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.root, args.package), sort_keys=True, allow_nan=False))
