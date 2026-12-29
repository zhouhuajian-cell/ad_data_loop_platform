"""Read-only RO P1 ledger reconciliation. Never dereference source or model paths."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile
import xml.etree.ElementTree as ET

from tsr_p0_audit import check, digest, encode, independent, load, secondary, sha
from tsr_p0_engine import BASE_SHA, overlaps
from tsr_p0_manifest import _pool_id
from tsr_p0_package import _box, _json, _merge, _xml, readback
from tsr_p0_scan import MODEL, TASK
from tsr_p1_batch import CUT, FAMILIES, ID
from tsr_p1_sources import JOB, baseline, load_sources


def read(path):
    check(not path.is_symlink(), "link")
    return load(path.read_bytes())


def prepare(root, old):
    job = read(root / "job.json")
    check(root.name == job["job_id"] == ID and job["country"] == "RO"
          and job["source_job"] == TASK and job["policy"] == "p1.1"
          and job["batch_size"] == 100, "job")
    for key, n in zip(("scanned", "valid", "excluded", "boxes", "detected"),
                      (24715, 20942, 3773, 19456, 8187)):
        check(job[key] == n, "population")
    parent = root.parent
    for name in ("screen.json", "tracks.json", "history.json", "suppress-samples.json",
                 "scan/complete.json"):
        check(sha((parent / name).read_bytes()) == job["bindings"][name], "binding " + name)
    screen = read(parent / "screen.json")
    tracks = read(parent / "tracks.json")
    blocked = set(read(parent / "suppress-samples.json"))
    check(len(blocked) == 600, "reserved")
    selection = read(root / "selection.json")
    pid = job["pool_id"]
    check(re.fullmatch("CLEAN_P0_[0-9a-f]{64}", pid), "pool_id")
    raw = (root / "pools" / (pid + ".json")).read_bytes()
    pool = load(raw)
    check(sha(raw) == job["pool_sha256"] and pool.pop("pool_id") == pid == _pool_id(pool),
          "pool_digest")
    check(all(re.fullmatch(r"part-\d+\.json", p)
              for p in read(parent / "scan/complete.json")["parts"]), "scan_name")
    frames, categories = [], Counter()
    for f, stage in load_sources(parent / "scan"):
        fid = f["frame_id"]
        past = old.get(fid)
        check((stage == "candidate") == bool(past)
              and (not past or encode(past["frame"]) == encode(f)), "baseline")
        reserved = fid in blocked
        if reserved and not (past and past["status"] == "passed"):
            categories["reserved_input"] += 1
            continue
        reason = past["reason"] if past else stage
        options = {}
        for t in f["targets"]:
            tid = t["target_id"]
            g = screen.get(tid)
            check(t["score"] >= CUT and t["source"] == MODEL
                  and (not g or g["frame_id"] == fid), "target")
            orig = t["shape"]
            proposed = bool(g and g["label"] != "unknown")
            if reason != "ok" and proposed:
                t.update(shape=g["label"], usable=True)
            elif reason == "face_geometry_unverified":
                t["usable"] = False
            if t["usable"]:
                track = tracks.get(tid)
                if reserved and track is None:
                    track = dict(track_id=tid, reason="reserved", quality=0., rank=1, track_size=1)
                check(track and track["track_id"] and t["shape"] in FAMILIES, "track")
                options[tid] = dict(orig=orig, proposed=proposed, track=track)
        if not options:
            categories["no_proposal"] += 1
            continue
        categories[reason] += 1
        expected = dict(p0_reason=reason, stage=stage, targets=options, reserved=reserved)
        check(encode(selection[fid]) == encode(expected), "selection")
        frames.append(f)

    def order(f):
        entry = selection[f["frame_id"]]
        reason = entry["p0_reason"]
        return (reason != "ok", reason != "face_geometry_unverified",
                min(t["track"]["rank"] for t in entry["targets"].values()),
                f["timestamp_ms"], f["frame_id"])

    frames.sort(key=order)
    check(len(selection) == job["candidates"] == len(frames) == len({f["path"] for f in frames})
          and categories == job["categories"], "coverage")
    expected = dict(country="RO", source_job=TASK, model=MODEL, cut=CUT, module="TSR",
                    state="done", frames=frames, frame_count=len(frames))
    check(encode(pool) == encode(expected), "pool")
    catalog = read(JOB / "materials.json")
    check(sha(encode(catalog)) == read(JOB / "job.json")["material_digest"], "catalog")
    pools = {s: [m for m in catalog[s] if re.fullmatch(pattern, m["material"])]
             for s, pattern in FAMILIES.items()}
    check(all(pools.values()) and encode(pools) == encode(read(root / "materials.json")), "materials")
    assets = {}
    for shape, group in catalog.items():
        for m in group:
            check(m["shape"] == shape and digest(m["sha256"]) not in assets
                  and type(m["semantic_verified"]) is bool and m["class"], "asset")
            assets[m["sha256"]] = m
    return frames, selection, assets, screen


def visual(v):
    flags, m = v["reasons"], v["metrics"]
    check(isinstance(flags, list) and v["accepted"] is (not flags), "visual")
    if not flags:
        check(.48 <= m["aspect_ratio_relative"] <= 2.08 and 0 <= m["change_p95"] <= 255
              and 0 <= m["bright_rim"] <= 1 and 0 <= m["outer_bright_fraction"] <= .55
              and -1.001 <= m["correlation"] <= 1.001 and type(m["strong_pixels"]) is int
              and 0 <= m["strong_pixels"] <= 6400
              and (m["strong_pixels"] < 100 or 0 <= m["missing_edges"] <= .74), "visual_metrics")
    return flags


def evidence(a, f, plan, token, pinned_stage=False):
    objects = a.get("objects", [])
    check(a["rendered"] is bool(plan) and len(objects) == len(plan), "rendered")
    if not plan:
        check(not {"objects", "records", "image", "image_sha256", "quality", "squares"} & a.keys(),
              "empty")
        return (a["targets"][0]["reason"] if a["targets"] else "no_asset"), "hold"
    records = a["records"]
    output = digest(a["image_sha256"])
    check(output != f["frame_id"] and len(records) == len(plan), "records")
    for i, ((t, m), o, r) in enumerate(zip(plan, objects, records)):
        x, y, right, bottom = _box(o["bbox"], f)
        check(o["target_id"] == t["target_id"] and encode(o["source_bbox"]) == encode(t["box"])
              and o["shape"] == o["scene_shape"] == t["shape"] and o["renderer"]
              and o["material"] == m["material"] and o["material_sha256"] == m["sha256"]
              and o["class"] == m["class"] and o["semantic_verified"] is m["semantic_verified"]
              and overlaps(o["bbox"], t["box"])
              and not any(overlaps(o["bbox"], p["bbox"]) for p in objects[:i]), "object")
        independent(r, i)
        # Deployed v1 supplies a pinned detector digest in quality, not per-object release metadata.
        release=r.get("perception_release")
        check(((release is None and pinned_stage) or (release and release.get("stage")=="tsr-output-qc"))
              and r.get("context_error") is None,"independent_identity")
        if r["status"] == "passed":
            pixel = r["pixel_check"]
            check(min(right-x, bottom-y) >= 24 and pixel["reason"] == "OK"
                  and .299 <= pixel["fill"] <= 1.051 and pixel["contour_w"] >= .55*(right-x)
                  and pixel["contour_h"] >= .55*(bottom-y), "pixel_evidence")
    for r in records:
        if r["status"] == "failed":
            check(not {"image", "quality", "squares"} & a.keys(), "early_failure")
            return r["reason"], "hold"
    suffix = (ID, "attempts", f["frame_id"], token, output + ".jpg")
    check(Path(a["image"]).parts[-5:] == suffix, "image_path")
    squares = Counter()
    for o, r in zip(objects, records):
        secondary(o, r, CUT, squares)
        if o["shape"] == "square":
            hints = o["square_qc"]
            check(isinstance(hints["defects"], list) and hints["semantic"] ==
                  ("conflict" if hints["class_id"] == 2 else "unverified"), "square_hints")
            if r["status"] == "passed" and not hints["defects"]:
                hit = r.get("full_frame_check") or r["model_check"]
                check(hints["location"] == "original"
                      and all(hints[k] == hit[k] for k in ("confidence", "class_id", "iou"))
                      and hints["decision"] == ("original_pass" if o["rc10m_check"]["matched"]
                                                else "review_missing"), "square_match")
    check(all(a["squares"].get(k) == n for k, n in squares.items())
          and all(squares[k] == n for k, n in a["squares"].items()), "squares")
    passed = all(r["status"] == "passed" for r in records)
    rc = all(o["rc10m_check"]["matched"] for o in objects)
    expected = dict(status="passed" if passed else "unchecked", passed=passed, rc10m=rc,
                    detector=BASE_SHA, cut=CUT, min_iou=.5)
    check(encode(a["quality"]) == encode(expected), "quality")
    if any(o.get("square_qc", {}).get("defects") for o in objects):
        return "defect_hint", "hold"
    if not passed:
        return "independent_unmatched", ("exception" if squares["qc3_exception"] else
                                         "candidate" if squares["qc3_candidate"] else "hold")
    if not rc:
        return "rc10m_unmatched", "exception"
    if any(o.get("square_qc", {}).get("semantic") == "conflict" for o in objects):
        return "semantic_conflict", "exception"
    if a.get("mode")=="outer":
        from tsr_p1_relocate import iou
        if any(iou(o["source_bbox"],o["bbox"])<.5 for o in objects):
            return "raw_overlap","hold"
    risks = [flag for o in objects for flag in visual(o["visual_check"])]
    return (risks[0], "hold") if risks else ("ok", "passed")


def terminal(f, sel, assets, screen, past, result, counts, pinned_stage=False):
    fid = f["frame_id"]
    token = digest(result["token"])
    attempts = result["attempts"]
    replay = bool(past and past["status"] == "passed")
    check(1 <= len(attempts) <= (1 if sel["reserved"] else 12)
          and (attempts[0]["mode"] == "replay") == replay, "attempts")
    targets = {t["target_id"]: t for t in f["targets"]}
    opts = sel["targets"]
    order = sorted(opts, key=lambda k: (opts[k]["track"]["rank"],
                                         -opts[k]["track"]["quality"], -targets[k]["score"]))
    seen = set()
    last = -1
    for i, a in enumerate(attempts):
        mode, entries = a["mode"], a["targets"]
        if mode == "replay":
            check(i == 0 and replay, "replay")
            original = past["attempts"][-1]
            keys = ("target_id", "material_sha256", "material")
            check([[e[k] for k in keys] for e in entries] ==
                  [[e[k] for k in keys] for e in original["targets"]], "replay_plan")
            if a["passed"]:
                check(a["image_sha256"] == original["image_sha256"], "replay_digest")
        elif mode == "selection":
            check(not entries and len(attempts) == 1 and not sel["reserved"], "selection_attempt")
        else:
            check(not sel["reserved"] and mode in ("legacy", "refit", "relight")
                  and len(entries) == 1, "mode")
            e = entries[0]
            tid = e["target_id"]
            pos = order.index(tid)
            key = tid, e["material_sha256"], mode
            check(last <= pos < 3 and key not in seen, "retry")
            seen.add(key)
            last = pos
            g = screen.get(tid, {})
            if mode != "legacy":
                check(g.get("geometry") and g["label"] == targets[tid]["shape"], "geometry")
            if mode == "relight":
                prev = attempts[i-1]
                check(i and prev["mode"] == "refit" and prev["reason"] == "pixel_check_failed"
                      and prev["targets"][0]["target_id"] == tid
                      and prev["targets"][0]["material_sha256"] == key[1], "relight")
        plan = []
        check(len({e["target_id"] for e in entries}) == len(entries), "duplicate_target")
        for e in entries:
            tid = e["target_id"]
            t, m = targets[tid], assets[e["material_sha256"]]
            check(tid in opts and t["shape"] == m["shape"] and e["material"] == m["material"]
                  and e["reason"] != "ok"
                  and e["reason"] and (mode == "replay" or
                  re.fullmatch(FAMILIES[t["shape"]], m["material"])), "choice")
            if e["reason"] == "rendered":
                plan.append((t, m))
        reason, route = evidence(a, f, plan, token, pinned_stage)
        passed = route == "passed"
        check(type(a["number"]) is int and a["number"] == i+1 and a["passed"] is passed
              and a["reason"] == reason and a["route"] == route
              and (not passed or i+1 == len(attempts)), "attempt_chain")
        counts["attempts"] += 1
        counts["rendered_attempts"] += int(a["rendered"])
        counts["rendered_objects"] += len(plan)
    counts["rendered_frames"] += int(any(a["rendered"] for a in attempts))
    check(result["frame_id"] == fid and result["reason"] == reason and result["route"] == route
          and result["status"] == ("passed" if passed else "failed")
          and ("record" in result) == passed, "terminal")
    if passed:
        expected = dict(frame=f, **{k: a[k] for k in ("image", "image_sha256", "objects", "quality")})
        check(encode(result["record"]) == encode(expected), "winner")
        counts["objects"] += len(plan)
        if len(attempts) > 1:
            counts["retry_passed"] += 1
            prior = {e["target_id"] for b in attempts[:-1] for e in b["targets"]}
            rendered = {o["target_id"] for b in attempts[:-1] for o in b.get("objects", [])}
            counts["retry_same_rendered_target"] += int(bool(
                rendered.intersection(o["target_id"] for o in a["objects"])))
            counts["retry_same_target" if prior.intersection(o["target_id"] for o in a["objects"])
                   else "retry_other_target"] += 1


def reconcile(db, frames, selection, assets, screen, old, pinned_stage=False):
    check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)] and
          db.execute("SELECT job, stopped, size, n FROM jobs").fetchall() ==
          [(ID, 0, 100, len(frames))], "queue")
    db.row_factory = sqlite3.Row
    counts, reasons = Counter(), Counter()
    winners, tokens, outputs = {}, set(), set()
    for i, row in enumerate(db.execute("SELECT * FROM items ORDER BY seq")):
        f = frames[i]
        fid = f["frame_id"]
        check(row["seq"] == i and row["job"] == ID and row["fid"] == fid
              and encode(load(row["frame"])) == encode(f), "queue_frame")
        check(row["state"] == "done" and row["result"]
              and all(row[k] is None for k in ("expires", "token", "owner")), "unfinished")
        failures = load(row["failures"])
        check(isinstance(failures, list) and len(failures) < 3
              and all(v["status"] == "failed" and v["reason"] for v in failures), "worker")
        counts["worker_failures"] += len(failures)
        result = load(row["result"])
        check(type(result["batch_id"]) is int and result["batch_id"] == i//100+1
              and result["token"] not in tokens, "lease")
        tokens.add(result["token"])
        terminal(f, selection[fid], assets, screen, old.get(fid), result, counts, pinned_stage)
        counts["done"] += 1
        counts[result["status"]] += 1
        reasons[result["reason"]] += 1
        if result["status"] == "passed":
            record = result["record"]
            check(record["image_sha256"] not in outputs and fid not in winners, "duplicate")
            outputs.add(record["image_sha256"])
            winners[fid] = record
    check(counts["done"] == len(frames), "missing_frame")
    return counts, reasons, winners


def recovery(old, winners):
    totals = Counter()
    for fid, past in old.items():
        ids = {o["target_id"] for o in winners.get(fid, {}).get("objects", [])}
        passed = past["status"] == "passed"
        original = ({o["target_id"] for o in past["record"]["objects"]} if passed else
                    {e["target_id"] for a in past["attempts"] for e in a["targets"]})
        rendered = {o["target_id"] for a in past["attempts"] for o in a.get("objects", [])}
        prefix = "p0_passed_" if passed else "p0_failed_"
        totals[prefix + ("missing" if not ids else "same_target" if ids & original
                         else "other_target")] += 1
        totals[prefix + "same_objects"] += len(ids & original)
        totals[prefix + "previously_rendered_objects"] += len(ids & rendered)
        if ids and rendered:
            totals[prefix + ("same_rendered_target" if ids & rendered
                             else "other_than_rendered_target")] += 1
    totals["new_frames"] = len(winners.keys() - old.keys())
    return totals


def delivery(package, winners, selection, selected, old=None):
    check(not package.is_symlink() and all(not p.is_symlink() and p.is_file()
                                          for p in package.iterdir()), "unsafe_package")
    manifest = read(package / "manifest.json")
    check(manifest["mode"] == "prelabel" and manifest["country"] == "RO", "package_policy")
    tracks, ids = set(), set()
    # Validate all labels first, even when a JPEG is missing.
    for row in manifest["frames"]:
        fid = digest(row["frame_id"])
        check(fid in winners and fid not in ids, "package_frame")
        ids.add(fid)
        ann = read(package / (fid + ".json"))
        actual, expected = ann["record"], winners[fid]
        check(encode({k: actual[k] for k in expected}) == encode(expected)
              and row["image_sha256"] == expected["image_sha256"], "package_record")
        check(_json(_merge(actual, ann["truth"], manifest["mode"])) == _json(ann), "labels")
        xml = (package / (fid + ".xml")).read_bytes()
        check(b"<!" not in xml and ET.tostring(ET.fromstring(xml)) == ET.tostring(_xml(ann)), "xml")
        for obj in expected["objects"]:
            track = selection[fid]["targets"][obj["target_id"]]["track"]["track_id"]
            check(track not in tracks, "duplicate_track")
            tracks.add(track)
    check(selected is None or ids == selected, "delivery_set")
    readback(package)
    report = dict(frames=len(ids), tracks=len(tracks), selection_checked=selected is not None)
    if old is not None:
        report["recovery"] = recovery(old, {fid: winners[fid] for fid in ids})
    return report


def audit(root, package=None, selection=None):
    root = Path(root).resolve(strict=True)
    old = baseline()
    frames, proposals, assets, screen = prepare(root, old)
    files = [root / "queue.db", root / "queue.db-wal"]

    def stamp():
        return [(p.stat().st_size, p.stat().st_mtime_ns) if p.exists() else None for p in files]

    before = stamp()
    with tempfile.TemporaryDirectory() as tmp:
        for p in files:
            if p.exists():
                shutil.copyfile(p, Path(tmp) / p.name)
        check(before == stamp(), "queue_changed")
        with closing(sqlite3.connect(str(Path(tmp) / "queue.db"))) as db:
            db.execute("PRAGMA query_only=ON")
            versions=read(root/"job.json").get("versions",{})
            pinned=(versions.get("quality_contract.py")=="8a3d062827a737473d6cf0051034e5e23c005109cb46493e05aa7a47cb1f6e0f"
                    and versions.get("tsr_p0_engine.py")=="1268f77dfa056f7c10757f851bb9990ddd7a000e109ad1bfad5560fc0a40eb95")
            counts, reasons, winners = reconcile(db, frames, proposals, assets, screen, old, pinned)
    selected = None
    if selection:
        values = read(Path(selection))
        check(isinstance(values, list) and len(values) == len(set(values))
              and set(values) <= winners.keys() and package, "selection_list")
        selected = set(values)
    report = delivery(Path(package), winners, proposals, selected, old) if package else None
    check(before == stamp(), "queue_changed")
    return dict(ok=True, counts=counts, reasons=reasons, recovery=recovery(old, winners), package=report)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root")
    parser.add_argument("--package")
    parser.add_argument("--selection")
    args = parser.parse_args()
    try:
        report = audit(args.root, args.package, args.selection)
    except Exception as exc:
        report = dict(ok=False, error=type(exc).__name__, detail=str(exc)[:180])
    print(json.dumps(report, sort_keys=True))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
