"""Publish reviewed RU supplement using the existing atomic evidence contract."""
import argparse
from collections import defaultdict, Counter
import json
from pathlib import Path
import subprocess
import zlib

import clip_flow as flow
import clip_refresh as refresh

PROJECT = "RU_compensate_2026"
POLICY = "ru-focus-reviewed-v1"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def grouped(rows, key="uid"):
    result = defaultdict(list)
    for row in rows:
        result[row[key]].append(row)
    return result


def run(root):
    for service in ("clip-evidence-detect", "clip-evidence-context"):
        if subprocess.run(["systemctl", "is-active", "--quiet", service]).returncode == 0:
            raise RuntimeError(f"{service} still active")
    lane = read(root / "lane-review.json")
    contact = read(root / "event-contact-review.json")
    geometry = grouped(read(root / "geometry-review.json")["accepted"], "id")
    signs = grouped(read(root / "sign-review.json")["accepted"])
    approved = {(r["uid"], str(r["track_id"])): r for r in lane["accepted"] + contact["meeting_accepted"]}
    overrides = grouped(contact["negative_overrides"])
    negatives = {r["uid"]: r for r in contact["negative_confirmed"]}
    with flow.db() as c:
        ids = [r[0] for r in c.execute("SELECT id FROM clips WHERE active=1 AND project=? ORDER BY id", (PROJECT,))]
    if len(ids) != 740:
        raise ValueError("unexpected RU scope")
    plans = []
    for uid in ids:
        event = read(root / "events" / (uid + ".json"))
        with flow.db() as c:
            row = c.execute("SELECT e.* FROM evidence_records e JOIN clips c USING(id) WHERE c.id=? AND c.active=1 AND c.project=? AND e.source_hash=c.src_hash", (uid, PROJECT)).fetchone()
        if not row:
            raise ValueError(uid)
        context = json.loads(zlib.decompress(row["context"]))
        if context.get("ru_focus_revision") == POLICY:
            continue
        revision = flow.evidence_revision(row)
        if event["revision"] != revision:
            raise ValueError("stale event " + uid)
        visual = {}
        for folder in ("visual", "crop"):
            file = root / folder / (uid + ".json")
            if file.exists():
                record = read(file)
                if record["revision"] != revision:
                    raise ValueError("stale vision " + uid)
                visual[folder] = record
        base = json.loads(row["confirmed"])
        additions = {}
        for record in visual.values():
            additions.update(record.get("geometry", {}))
        for review in geometry[uid]:
            additions[review["dim"]] = dict(review, method=review["reason"])
        tracks = defaultdict(list)
        for review in signs[uid]:
            track = dict(visual[review["folder"]]["sign_tracks"][review["label"]][review["track_index"]])
            track["visual_review"] = review
            if review["verified_label"] != review["label"]:
                track["scores"] = [None] * len(track["frames"])
                track["max_conf"] = 0.0
            tracks[review["verified_label"]].append(track)
        accepted = []
        for item in event.get("events", []):
            if item["label"] in ("车辆变道", "对向会车"):
                review = approved.get((uid, str(item["proof"].get("track_id"))))
                if not review:
                    continue
                item = dict(item, label=review["label"], visual_review=review)
            accepted.append(item)
        for review in overrides[uid]:
            accepted.append(dict(label=review["label"], verified=True, rule="visible_sequence_review", proof=review))
        negative = negatives.get(uid) if not accepted else None
        retract = "无事件" in base.get("events", []) and bool(accepted or event.get("risks")) and not negative
        focus = dict(baseline=base, geometry=additions, sign_tracks=tracks, events=accepted,
                     negative=negative, retract_negative=retract, event_assessment=event.get("assessment", {}),
                     event_risks=event.get("risks", []), source_revision=revision, event_policy=event.get("policy"),
                     event_state=event.get("state"))
        plans.append((uid, row["source_hash"], row["evidence"], context, revision, focus))
    print("validated", len(plans), flush=True)
    counter = Counter()
    failures = []
    for uid, src, payload, context, revision, focus in plans:
        try:
            context["ru_focus_revision"] = POLICY
            context["ru_focus_review"] = focus
            verified = refresh.publish(uid, src, payload, context, completed_revision=revision)
            counter.update(dim for dim, values in verified.items() if values)
            counter["completed"] += 1
        except Exception as exc:
            failures.append([uid, str(exc)])
        if (counter["completed"] + len(failures)) % 10 == 0:
            print(dict(counter), "failed", failures[-2:], flush=True)
    (root / "publish-status.json").write_text(json.dumps(dict(counts=counter, failures=failures), ensure_ascii=False), encoding="utf8")
    if failures:
        raise RuntimeError(f"{len(failures)} publications failed")


def apply(summary, context, verified, manual):
    review = context.get("ru_focus_review")
    if not review:
        return
    baseline = review["baseline"]
    for dim, values in baseline.items():
        if dim not in manual:
            verified[dim] = list(values)
    for dim, proof in review["geometry"].items():
        if dim not in manual and not verified.get(dim):
            verified[dim] = [proof["label"]]
            context["proof"][dim] = proof
    if "traffic_sign" not in manual and review["sign_tracks"]:
        verified["traffic_sign"] = sorted((set(verified["traffic_sign"]) - {"无交通标志"}) | set(review["sign_tracks"]))
        proof = summary["proof"].setdefault("traffic_sign", {})
        for label, tracks in review["sign_tracks"].items():
            existing = proof.setdefault(label, [])
            for track in tracks:
                if not any(t["frames"] == track["frames"] and t["boxes"] == track["boxes"] for t in existing):
                    existing.append(track)
        context["proof"]["traffic_sign"] = dict(method="原始画面高分辨率标志复核", tracks=review["sign_tracks"])
    if "events" not in manual:
        events = set(verified["events"])
        if review["retract_negative"] or review["events"]:
            events.discard("无事件")
            if not events:
                context["proof"].pop("events", None)
        events.update(item["label"] for item in review["events"])
        if review["negative"] and not events:
            events.add("无事件")
        verified["events"] = sorted(events)
        if review["events"] or review["negative"]:
            context["proof"]["events"] = dict(method="逐帧相机与实际轨迹复核", events=review["events"], negative=review["negative"], assessment=review["event_assessment"])
        if review["retract_negative"]:
            context.setdefault("retractions", []).append(dict(dim="events", values=["无事件"], reason="连续真实轨迹存在新增事件或未排除的运动"))
    for dim, values in verified.items():
        context["verified"][dim] = list(values)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    run(parser.parse_args().output)
