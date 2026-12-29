"""RC11 split audit. Pinned metadata only. No images, labels files or blind paths."""
import argparse
import bisect
import hashlib
import itertools
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath

BASE = Path("/data/models/tsr_sign_global/runs")
DATA = BASE / "rc10_1228/data1"
PANELS = BASE / "tsr-recovery-rc8-20261227/panels1"
P1 = Path("/data/tsr_p0_runs/ro-p1-890de4a3-20261229")
DELIVERY = P1 / "RO-890de4a3-P1/delivery"
STAMP = {
    "ready": "22e8afda2f280d8d5848b9912ea0759bc73d186c771735c875f37a6d0ebc96a3",
    "panels": "e196099a0bddf4dc3ea5b1a84c87f5b9fa6c1307de25086040b4317c70261e40",
    "package": "82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70",
    "blind_digest_list": "5091b7685622df87f08e2e339be80fa2dd23a1071a0a0ca01095f6314178f864",
    "selection": "d10deb5c79d4264941b5f603b72cb726324492deafea652a01691ec975e298c4",
    "tasks": "3198933b2f551c705490f49518ed3f7223746a139bf35fd6aacac751915da589",
}
TEST = ("native", "external", "site", "calibration")
HEX = re.compile(r"[0-9a-f]{64}")
GUARD_S = 120
YEAR = (1767225600, 1798761600)  # [2026-01-01, 2027-01-01) UTC


def check(cond, message):
    if not cond:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checked(path, pin, lines=False):
    data = path.read_bytes()
    check(digest(data) == pin, "changed metadata: " + path.name)
    if lines:
        return (json.loads(row) for row in data.splitlines())
    return json.loads(data)


def sha(s):
    check(isinstance(s, str) and HEX.fullmatch(s), "invalid hash")
    return s


def p1_rows():
    manifest = DELIVERY / "packages" / STAMP["package"]
    doc = checked(manifest / "manifest.json", STAMP["package"])
    ids = checked(DELIVERY / "selection.json", STAMP["selection"])
    tasks = checked(DELIVERY / "truth/tasks/frames.json", STAMP["tasks"])
    keyed = {t["frame_id"]: t for t in tasks}
    check(len(ids) == len(set(ids)) == len(tasks) == len(keyed) == 1060, "P1 count")
    check([f["frame_id"] for f in doc["frames"]] == ids and set(keyed) == set(ids), "P1 order")
    for f in doc["frames"]:
        sid = sha(f["frame_id"])
        r = checked(manifest / (sid + ".json"), f["json_sha256"])["record"]
        frame = r["frame"]
        check(frame["sha256"] == frame["frame_id"] == sid, "P1 source")
        check(r["image_sha256"] == f["image_sha256"] != sid, "P1 render")
        check(frame["country"] == "RO" and len(r["objects"]) == 1, "P1 scope")
        task = keyed[sid]
        check(task["path_sha256"] == digest(frame["path"].encode()), "P1 path")
        check(all(frame[k] == v for k, v in task.items() if k != "path_sha256"), "P1 binding")
        obj = r["objects"][0]
        yield dict(sha=sid, image_sha=r["image_sha256"], source=frame["path"], country="RO",
                   time=frame["timestamp_ms"] / 1000, shape=obj["shape"],
                   track=r["track_evidence"][obj["target_id"]]["track_id"])


def normalized(path):
    path = str(PurePosixPath(path.replace("\\", "/"))).casefold()
    return path.split("/v3-ro-20261226/raw/", 1)[-1]


def timestamp(row):
    for k in ("time", "stamp"):
        if row.get(k) is not None:
            t = float(row[k])
            return t if YEAR[0] <= t < YEAR[1] else None
    path = normalized(row.get("source") or row.get("path", ""))
    stem = PurePosixPath(path).stem
    if path.endswith(".jpg"):
        match = re.search(r"(?:^|_)([12]\d{12})(?:_|$)", stem)
        if match:
            t = int(match.group(1)) / 1000
            return t if YEAR[0] <= t < YEAR[1] else None
        if re.fullmatch(r"[12]\d{9}(?:\.\d+)?", stem):
            t = float(stem)
            return t if YEAR[0] <= t < YEAR[1] else None
    return None


def key(row):
    """Unify aliases, retaining distinct source and encoded-image hashes."""
    origin, image = sha(row.get("source_sha", row["sha"])), sha(row.get("image_sha", row["sha"]))
    aliases = {origin, image, sha(row["sha"])}
    if "pixel_sha" in row:
        aliases.add(sha(row["pixel_sha"]))
    paths = {normalized(row[k]) for k in ("source", "path") if row.get(k)}
    for path in paths:
        stem = PurePosixPath(path).stem
        if HEX.fullmatch(stem):
            aliases.add(stem)
    src = normalized(row["source"]) if row.get("source") else ""
    clip = (PurePosixPath(src).stem if src.endswith(".vin") else
            PurePosixPath(src).parent.name if src.endswith(".jpg") else "")
    rec = re.sub(r"_\d+$", "", clip)
    day = re.search(r"/(20\d{6})/", src)
    vehicle = re.match(r"^/mnt/logs_new/([^/]+)/", src)
    group = row.get("group") or row.get("route")
    if not group and row.get("split") == "val":
        group = str(PurePosixPath(normalized(row["path"])).parent)
    return dict(name=row.get("name", row["sha"]), origin=origin, image=image,
                aliases=aliases, paths=paths, clip=clip, recording=rec,
                group=normalized(group) if group else "", time=timestamp(row),
                vehicle=vehicle.group(1) if vehicle else "", date=day.group(1) if day else "",
                country=row.get("country", ""), track=row.get("track", ""),
                shape=row.get("shape", ""), kind=row.get("kind", ""),
                boxes=len(row["labels"]["front"]) if "labels" in row else None)


def index(rows):
    tags, times = defaultdict(set), defaultdict(list)
    for r in rows:
        for attr in ("aliases", "paths"):
            tags[attr].update(r[attr])
        for attr in ("origin", "image", "clip", "recording", "group", "track"):
            if r[attr]:
                tags[attr].add(r[attr])
        if r["time"] is not None:
            for attr in ("country", "vehicle"):
                if r[attr]:
                    times[attr, r[attr]].append(r["time"])
    for values in times.values():
        values.sort()
    return tags, times


def nearest(times, row, field):
    seq = times.get((field, row[field]))
    t = row["time"]
    if not seq or t is None:
        return None
    i = bisect.bisect_left(seq, t)
    return min(abs(t - x) for x in seq[max(0, i - 1):i + 1])


def compare(a, b):
    ua, ub = a[0], b[0]
    return {k: len(ua[k] & ub[k]) for k in
            ("aliases", "paths", "clip", "recording", "group", "track", "origin", "image")}


def conflicts(rows, reserved):
    tags, times = reserved
    out = []
    for r in rows:
        reasons = [k for k in ("aliases", "paths") if not r[k].isdisjoint(tags[k])]
        reasons.extend(k for k in ("clip", "recording", "group", "track") if r[k] and r[k] in tags[k])
        for field in ("country", "vehicle"):
            near = nearest(times, r, field)
            if near is not None and near <= GUARD_S + 1e-6:
                reasons.append("near_" + field)
        if reasons:
            out.append(dict(name=r["name"], reasons=reasons))
    return out


def proximity(rows, left, field="country"):
    values = [(r, nearest(left[1], r, field)) for r in rows]
    measured = [(r, d) for r, d in values if d is not None]
    return dict(comparable=len(measured), unknown=len(rows) - len(measured),
                nearest_s=round(min(d for _, d in measured), 6) if measured else None,
                countries={cc: round(min(d for r, d in measured if r["country"] == cc), 6)
                           for cc in sorted({r["country"] for r, _ in measured})},
                within={str(t): sum(d <= t + 1e-6 for _, d in measured)
                        for t in (2, 10, 30, 120, 180, 600)})


def profile(rows, cache):
    tags, _ = cache
    countries = defaultdict(Counter)
    for r in rows:
        if r["country"]:
            stats = countries[r["country"]]
            stats["rows"] += 1
            if r["boxes"] is not None:
                stats["boxes"] += r["boxes"]
                stats["without_front"] += r["boxes"] == 0
    return dict(rows=len(rows), distinct={k: len(tags[k]) for k in
                ("origin", "image", "clip", "recording", "group", "track")},
                countries=dict(countries), known_time=sum(r["time"] is not None for r in rows),
                dates_present=Counter(r["date"] for r in rows if r["date"] and r["country"] == "RO"),
                shapes=Counter(r["shape"] for r in rows if r["shape"]),
                kinds=Counter(r["kind"] for r in rows if r["kind"]))


def schedule(train, names):
    actual = Counter(itertools.chain.from_iterable(names))
    by_name = {r["name"]: r for r in train}
    check(len(by_name) == len(train) and set(actual) == set(by_name), "train/plan mismatch")
    sources = Counter()
    counts = Counter()
    for name, n in actual.items():
        sources[by_name[name]["origin"]] += n
        counts[by_name[name]["kind"]] += n
    return dict(steps=list(map(len, names)), row_uses=Counter(actual.values()), kinds=counts,
                source_uses=Counter(sources.values()), unique_source_keys=len(sources))


def linked_groups(rows):
    """Return panel image ID to opaque recording/annotation group, never a source path."""
    groups = {}
    for r in rows:
        value = r["recording"] or r["group"]
        if value:
            groups[r["image"]] = digest(value.encode())
    return groups


def close_names(rows, cache, guard, field="name"):
    out = []
    for r in rows:
        d = nearest(cache[1], r, "country")
        if d is not None and d <= guard + 1e-6:
            out.append(r[field])
    return sorted(out)


def run():
    ready = checked(DATA / "ready.json", STAMP["ready"])
    panels = checked(PANELS / "panels.json", STAMP["panels"])["panels"]
    blind = checked(P1 / "suppress-samples.json", STAMP["blind_digest_list"])
    check(len(blind) == len(set(blind)) == 600, "blind digest count")
    selection = checked(DELIVERY / "selection.json", STAMP["selection"])
    check(set(blind).isdisjoint(selection), "P1 overlaps blind")
    groups = {"train": [], "val": [], "p1": [key(v) for v in p1_rows()]}
    for row in checked(DATA / "rows.jsonl", ready["rows"], lines=True):
        check(row["split"] in ("train", "val"), "split")
        groups[row["split"]].append(key(row))
    check(len(groups["train"]) == ready["train"], "train count")
    plan = schedule(groups["train"], checked(DATA / "plan.json", ready["plan"]))
    for name in TEST:
        groups[name] = [key(v) for v in checked(PANELS / (name + ".jsonl"), panels[name], lines=True)]
    groups["blind"] = [key({"sha": d}) for d in blind]
    cache = {k: index(rows) for k, rows in groups.items()}
    profiles = {k: profile(rows, cache[k]) for k, rows in groups.items()}
    for k in groups:
        check(profiles[k]["rows"] == profiles[k]["distinct"]["image"], "duplicate image in " + k)
    check(profiles["p1"]["distinct"]["track"] == 1060, "P1 tracks")
    pairs = {a + " x " + b: compare(cache[a], cache[b]) for a, b in itertools.combinations(groups, 2)}
    reuse = index(itertools.chain.from_iterable(groups[k] for k in TEST + ("blind",)))
    train, val, sim = groups["train"], groups["val"], groups["p1"]
    forbidden = dict(exclude_train=conflicts(train, reuse), exclude_p1=conflicts(sim, reuse),
                     reserve_val_names=sorted(r["name"] for r in val),
                     val_within_120s_of_train=close_names(val, cache["train"], 120),
                     unknown_site_stamp=sorted(r["name"] for r in groups["site"] if r["time"] is None),
                     unknown_calibration_stamp=sorted(r["name"] for r in groups["calibration"] if r["time"] is None),
                     native_within_600s_of_train=close_names(groups["native"], cache["train"], 600),
                     native_sha_within_600s_of_train=close_names(groups["native"], cache["train"], 600, "image"),
                     site_within_120s_of_calibration=close_names(groups["site"], cache["calibration"], 120))
    check(not pairs["train x val"]["aliases"], "RC10 train/val overlap")
    check(not pairs["train x p1"]["aliases"] and not pairs["val x p1"]["aliases"], "P1 reuse")
    for a, b in itertools.combinations(TEST + ("blind",), 2):
        check(not pairs[a + " x " + b]["aliases"], "panel reuse")
    distances = {}
    for a, b in itertools.product(("train", "p1"), ("val",) + TEST):
        distances[a + " x " + b] = proximity(groups[b], cache[a])
        if b == "native":
            distances[a + " x " + b + " by_vehicle"] = proximity(groups[b], cache[a], "vehicle")
    distances["calibration x site"] = proximity(groups["site"], cache["calibration"])
    distances["calibration x native"] = proximity(groups["native"], cache["calibration"])
    distances["site x native"] = proximity(groups["native"], cache["site"])
    panel_groups = {k: linked_groups(groups[k]) for k in TEST}
    for k in ("native", "site", "calibration"):
        check(len(panel_groups[k]) == len(groups[k]), "incomplete group mapping")
    return dict(pins=dict(STAMP, rows=ready["rows"], plan=ready["plan"], panel_jsonl=panels),
                profiles=profiles, schedules=plan, overlap=pairs, time_gaps_s=distances,
                guard_s=GUARD_S, indices=forbidden, panel_groups=panel_groups,
                restrictions=["metadata_only", "no_blind_lineage", "no_external_timestamps",
                              "partial_vehicle_timestamps", "no_pretraining_lineage",
                              "site_and_calibration_are_old_val", "p1_is_prelabel"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    dest = parser.add_mutually_exclusive_group(required=True)
    dest.add_argument("--ssh-report", type=Path, help="new private local file")
    dest.add_argument("--read-fixed", action="store_true", help="read pinned metadata to stdout")
    args = parser.parse_args()
    if args.read_fixed:
        print(json.dumps(run(), sort_keys=True))
        return
    target = args.ssh_report
    if target.exists():
        raise FileExistsError(target)
    src = Path(__file__).read_bytes()
    call = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "root@10.2.248.34",
            "/opt/ad_mining/venv/bin/python -B - --read-fixed"]
    result = subprocess.run(call, input=src, stdout=subprocess.PIPE, check=True, timeout=180)
    report = json.loads(result.stdout)
    report["code_sha256"] = digest(src)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps({k: len(v) for k, v in report["indices"].items()}, sort_keys=True))


if __name__ == "__main__":
    main()
