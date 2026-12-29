"""Select a small, conservative L2 review cohort from an independently replayed P1 overlay."""
import argparse
from collections import Counter
import json
from pathlib import Path

import cv2
import numpy as np

if __package__:
    from . import tsr_p2_source as src
    from .tsr_p2_scene import SPEED
else:
    import tsr_p2_source as src
    from tsr_p2_scene import SPEED


WINDOW_MS = 30_000
RECEIPT = "c835b85fa18b656fce180833fecdc61df72c0d03ed9cbef3af4f1d6623a17c21"
VERSION = "ro-review-1"


def surroundings(image, box):
    """Look for amber panels and the yellow/white two-band pattern next to a speed symbol."""
    x, y, u, v = box
    w, h = u-x, v-y
    patch = image[y:y+round(2.2*h), x:x+3*w]
    if patch.shape[:2] != (round(2.2*h), 3*w):
        return dict(clipped=True)
    hue, sat, val = cv2.split(cv2.cvtColor(patch, cv2.COLOR_BGR2HSV))
    yellow = (hue >= 10) & (hue <= 40) & (sat >= 48) & (val >= 35)
    neutral = (sat < 48) & (val > 65)
    core = yellow[h//4:3*h//4, w//4:3*w//4]
    lower = np.s_[round(1.35*h):round(2.1*h), w//2:3*w]
    return dict(clipped=False, yellow_core=round(float(core.mean()), 4),
                yellow_side=round(float(yellow[:h, w:3*w].mean()), 4),
                yellow_below=round(float(yellow[lower].mean()), 4),
                white_below=round(float(neutral[lower].mean()), 4))


def stacked(record):
    obj, = record["objects"]
    x, y, u, v = obj["source_bbox"]
    side = max(u-x, v-y)
    for t in record["frame"]["targets"]:
        if t["target_id"] != obj["target_id"]:
            a, b, r, s = t["box"]
            if abs(x+u-a-r) <= 1.5*side and abs(y+v-b-s) <= 5*side:
                return True
    return False


def inspect(record, row, image):
    obj, = record["objects"]
    role = row["panel"]["family"]
    number = row["panel"]["number"]
    src.require(obj["class"] in row["options"] and role in ("speed", "crossing")
                and row["training_eligible"] is False and obj["semantic_verified"] is False,
                "unapproved trial role")
    flags, metrics = [], {}
    if role == "speed":
        speed = SPEED.fullmatch(obj["class"])
        src.require(speed and type(number) is int, "missing paired reading")
        proposed = int(speed[1])
        metrics = surroundings(image, obj["source_bbox"])
        if metrics["clipped"]:
            flags.append("panel_edge")
        else:
            if metrics["yellow_core"] >= .45:
                flags.append("colored_speed_face")
            if (metrics["yellow_side"] >= .55 and metrics["white_below"] >= .45
                    and metrics["yellow_below"] <= .15):
                flags.append("locality_board")
        if proposed > number:
            # Keep potential work-zone, curve, ramp and stacked restrictions out of auto-selection.
            if stacked(record):
                flags.append("raised_with_companion")
            if (row["scene"]["label"] == "divided_fast" and number <= 70):
                flags.append("raised_near_access")
            if row["scene"]["junction"] or row["scene"]["work_zone"] or row["scene"]["crossing"]:
                flags.append("raised_near_hazard")
    elif not row["scene"]["crossing"] or row["scene"]["label"] != "built_up":
        flags.append("no_crossing_evidence")
    return dict(flags=flags, metrics=metrics)


def choose(records, rows, source):
    """A time group is a conservative sampling limit, not a physical sign identifier."""
    decisions = {}
    groups = {}
    def stamp(k):
        return records[k]["frame"]["timestamp_ms"]
    for k in sorted(records, key=lambda x: (stamp(x), x)):
        rec = records[k]
        f = rec["frame"]
        image = source(f)
        decision = inspect(rec, rows[k], image)
        decisions[k] = decision
        if decision["flags"]:
            continue
        profile = rows[k]["panel"]
        group = (f["camera"], f["path"].rsplit("/", 1)[0], profile["family"], profile["number"])
        windows = groups.setdefault(group, [])
        if not windows or stamp(k) - stamp(windows[-1][0]) > WINDOW_MS:
            windows.append([])
        windows[-1].append(k)
    def order(k):
        rec = records[k]
        obj = rec["objects"][0]
        x, y, u, v = obj["source_bbox"]
        return (bool(rows[k]["hints"]["extra"]), -min(u-x, v-y),
                -rec["symbol_check"]["prediction"]["score"], k)
    for windows in groups.values():
        for window in windows:
            representative = min(window, key=order)
            for k in window:
                decisions[k]["representative"] = representative
                if k != representative:
                    decisions[k]["flags"].append("time_group")
    return [k for k in sorted(records) if not decisions[k]["flags"]], decisions


def release(root, receipt_sha=RECEIPT):
    from tsr_p0_pipeline import exclusive
    run = src.environment(root)
    trial = run / "RO-890de4a3-P2"
    with exclusive(run):
        receipt = json.loads(src.checked(trial / "receipt.json", receipt_sha))
        receipt_rows = json.loads(src.checked(trial / "decisions.json", receipt["decisions"]))
        src.require(receipt["source"] == src.PIN and receipt["mode"] == "prelabel"
                    and receipt["training_eligible"] is False, "wrong trial scope")
        rows = json.loads(src.checked(run / "context.json", receipt["context"]))["rows"]
        cohort = src.records(src.PACK, full=False)
        src.sources(cohort)
        folder = trial / "packages" / src.package._digest(receipt["package"])
        manifest = src.package.readback(folder)
        src.require(not manifest["training_eligible"] and manifest["mode"] == "prelabel", "trial scope")
        records = {r["frame_id"]: src.read(folder / (r["frame_id"] + ".json"))["record"]
                   for r in manifest["frames"]}
        src.require(records.keys() == {k for k, d in receipt_rows.items()
                                       if d["outcome"] in ("retained", "reworked")}, "trial mismatch")
        ids, checks = choose(records, rows, src.original)
        output = run / "review"
        output.mkdir(exist_ok=True)
        src.require(output.resolve() == output, "linked review path")
        src.put(output / "checks.json", checks)
        review = []
        tracks = set()
        for k in ids:
            r, row = records[k], rows[k]
            obj, = r["objects"]
            track = r["track_evidence"][obj["target_id"]]["track_id"]
            src.require(track not in tracks and r["frame"] == cohort[k]["frame"]
                        and r["track_evidence"] == cohort[k]["track_evidence"], "lineage")
            tracks.add(track)
            note = dict(source=src.PIN, trial=folder.name, policy=VERSION,
                        decision=receipt_rows[k]["outcome"], context=receipt["context"],
                        evidence_sha256=src.digest(src.package._json(row)), scene=row["scene"]["label"],
                        original_role_hint=row["panel"]["family"], road_semantics_verified=False)
            review.append(dict(r, image=str(folder / (k + ".jpg")), context_check=note))
        dest = output / "packages"
        if (output / "receipt.json").exists():
            pack = dest / src.package._digest(src.read(output / "receipt.json")["package"])
        else:
            pack = src.package.build_package(review, dest, mode="prelabel")
        verified = src.package.readback(pack)
        src.require(verified["mode"] == "prelabel" and not verified["training_eligible"]
                    and verified["frame_count"] == verified["object_count"] == len(ids)
                    and [r["frame_id"] for r in verified["frames"]] == ids, "review scope")
        for k, record in zip(ids, review):
            src.require(src.read(pack / (k + ".json"))["record"] == record, "unexpected record")
        result = dict(policy=VERSION, source=src.PIN, trial=folder.name, package=pack.name,
                      checks=src.file_sha(output / "checks.json"), code=src.file_sha(Path(__file__)),
                      context=receipt["context"], trial_receipt=receipt_sha, training_eligible=False,
                      mode="prelabel", window_ms=WINDOW_MS, distinct_tracks=len(tracks),
                      reviewed=len(records), selected=len(review),
                      kept=Counter(receipt_rows[k]["outcome"] for k in ids),
                      materials=Counter(r["objects"][0]["material"] for r in review),
                      roles=Counter(rows[k]["panel"]["family"] for k in ids),
                      primary_exclusions=Counter(r["flags"][0] for r in checks.values() if r["flags"]))
        src.require(result["selected"] + sum(result["primary_exclusions"].values()) == len(records),
                    "review counts")
        src.put(output / "receipt.json", result)
        print(json.dumps(result, sort_keys=True))
        print("review receipt", src.file_sha(output / "receipt.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--receipt", default=RECEIPT)
    args = parser.parse_args()
    release(args.directory, args.receipt)
