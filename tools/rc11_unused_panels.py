"""Read pinned TSR run metadata, never images. Recheck the private pressure-test list offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
from collections import Counter

if __file__ != "<stdin>":
    if __package__:
        from . import rc11_split_audit as split
    else:
        import rc11_split_audit as split

BASE = Path("/data/models/tsr_sign_global/runs")
RC8 = BASE / "tsr-recovery-rc8-20261227"
RC10 = BASE / "rc10_1228"
ARM = RC10 / "serial1/rc10m"
STAGE = BASE / "tsr-first-stage-20261227"
FLEET = BASE / "tsr-fleet-eval-20261227/photos"
OLD = BASE / "v3-ro-20261226"
BR_TH = BASE / "v4-rc3-20261226"
COUNTRIES = ("AT", "BR", "CZ", "DE", "ID", "RO", "RU", "SK", "TH")
RESERVE_SHA = "cb7fe7e87e4991499834e5f9b1d57b0a34ec5058f2ce88112f0d517a4b9ee820"
EARLY_SHA = "fead57eb1c999b965daaf0a8376fa0edbd2b322758d64fbe8e1b62180b5869bb"
REPORT_SHA = "9c1effb2cae2aefe6c4fb5ef3449200ca7e6b6001afe145da3c4c94f9263e403"
ANCHORS = {
    "rc11": "a6de92c802cfea85f272fd6109ff023e4ee84b05a1ebf245c64a568aeb909a2b",
    "trained": "97b9034213f1c191afa6eb3c0c730abb16273356f22d36ee31c59d6d862524e3",
    "comparison": "d858354443b585841bac76511cfb24f4411862743ba2ee056f583fb1cfa5f31f",
    "early_scores": "f3e600b5a68fec1d73f1d0f7d01079612a69f9bb2f2851c52138c401990ae884",
    "early_sources": "5b5d0dc7f93f696ec300387c95096a96905193f37c49aafacf7ae7c306ac619f",
    "ro": "ed6b965adcac1f778c662e43ce5b0ebfb10b53644aaafb4b596ae36a6657d1cf",
    "inventory": "5ac2f40e706cb83b5d549bab9bc5da447512b8d4ad544f0efc1c249864813750",
    "external_subset": "5a68400196fd4fcff6a878653acceced6d7b644ac7cb3583f233a3b253f3d060",
    "quarantine": "652ee72fc6e8886e41c9517ce7e0cf7a2cfcf1ccfa2b6b93f43076fe66ea6857",
    "old_xml": "90a059734f249f66c9e22871d2953cb4be5e90a0614d6621301129e1d960a18b",
    "old_exclusions": "1a524bbbf73044065d00dec67271fabf20497a62b67fa2df5ebb29e88b681b5d",
    "seq": "8c59471fa36fd243b15e997abb6186c7fe355dc10b8c978be8980ed6aeeb9849",
    "BR": "8f2f149ef84d1909c32c55dae09b2ad3a889d52fc037232ea9ab3a6bdc2ff2cd",
    "TH": "a621a8e15920f35ed8c826666fd3262ecc9e2bed71bd1279c87916e6bad6d4fc",
    "challenge": "f6d2f98385443cb736683b7aa631dd2987511055d989d0ae7e3a7c8e2d460ab2",
    "fleet_scores": "19640f31ca4973b66f528da1149c0282d180ec62ad55c66c88532b4875a76bbf",
    "fleet_review": "69ac2ea3c3d68c54087e957039a42e3371c1cd8d5d8960da2b16c1ae4a0c9ce5",
    "empty": "4aeba37218dfe9be6450f9631bd4dd7631a61bb45d4c1af200934003684999a1",
}


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def metadata(path):
    path.relative_to(BASE)
    split.check(path.suffix in (".json", ".jsonl") and path.resolve(strict=True) == path
                and path.is_file(), "non-regular manifest or link")
    return path.read_bytes()


class Reader:
    def __init__(self):
        self.pins = {}

    def __call__(self, path, pin):
        raw = metadata(path)
        split.check(split.digest(raw) == split.sha(pin), "manifest changed: " + path.name)
        self.pins[path.relative_to(BASE).as_posix()] = pin
        if path.suffix == ".jsonl":
            return (json.loads(line) for line in raw.splitlines())
        return json.loads(raw)


def unique(rows):
    by_sha = {split.sha(r["sha"]): r for r in rows}
    split.check(len(by_sha) == len(rows), "duplicate SHA")
    return by_sha


def country_counts(rows):
    return Counter(r["country"] for r in rows)


def panel_counts(rows):
    return dict(frames=len(rows), country=country_counts(rows),
                without_front=sum(r["boxes"] == 0 for r in rows),
                boxes=sum(r["boxes"] for r in rows))


def make_key(row):
    # Fleet and RC3 use packet for the original encoding. Fleet names pixel_sha as pixel.
    result = split.key(dict(row, name=row["sha"]))
    for field in ("pixel", "packet"):
        if field in row:
            result["aliases"].add(split.sha(row[field]))
    return result


def hits(rows, ref):
    return {v["name"]: v["reasons"] for v in split.conflicts(rows, ref)}


def tally(conflicts):
    return Counter(reason for reasons in conflicts.values() for reason in reasons)


def reference_data(read, stats):
    rc11 = read(BASE / "rc11_ro_20261229/audit.json", ANCHORS["rc11"])
    trained = read(ARM / "fit/trained.json", ANCHORS["trained"])
    comparison = read(ARM / "comparison/report.json", ANCHORS["comparison"])
    split.check(rc11["base"] == trained["best"] == comparison["weight"]
                and rc11["dataset"] == trained["data"] and rc11["policy"] == comparison["policy"]
                and not rc11["full_ground_truth"] and not rc11["formal_eligible"], "model lineage")
    data = read(RC10 / "data1/ready.json", trained["data"])
    groups = read(RC10 / "group1/ready.json", data["group"])
    policy = read(ARM / "policy/policy.json", rc11["policy"])
    scope = read(RC10 / "scope1/ready.json", data["scope"])
    panels = read(RC8 / "panels1/panels.json", policy["panels"])
    native = read(RC8 / "truth2/lock.json", panels["native"])
    split.check(scope["panels"] == policy["panels"] and policy["data"] == "calibration"
                and native["review"] == "assistant_visual" and native["approved"] == []
                and set(comparison["test"]) == {"external", "native", "site"}, "panel use")
    refs = {k: [make_key(r) for r in read(RC8 / "panels1" / (k + ".jsonl"), pin)]
            for k, pin in panels["panels"].items()}
    stats["panels"] = {k: panel_counts(rows) for k, rows in refs.items()}
    outside = {r["image"] for r in refs["external"]}
    adjudicated = list(read(RC10 / "scope1/external.jsonl", scope["external"]))
    subset = read(OLD / "holdout/test.json", ANCHORS["external_subset"])
    small = [r for sub in subset.values() for r in sub]
    split.check(set(unique(small)) <= outside == set(unique(adjudicated)), "external IDs")
    stats["external"] = dict(legacy_subset=len(small), by_country=scope["counts"],
                             roles=Counter(obj["role"] for v in adjudicated for obj in v["objects"]))
    refs.update(train=[], val=[])
    for row in read(RC10 / "data1/rows.jsonl", data["rows"]):
        item = make_key(row)
        item["boxes"] = row["boxes"]
        refs[row["split"]].append(item)
    split.check(len(refs["train"]) == data["train"] == rc11["train"], "training count")
    train = split.index(refs["train"])
    val = {r["image"] for r in refs["val"]}
    known = {r["image"] for k in ("site", "calibration") for r in refs[k]}
    split.check(known <= val and len(known) == len(refs["site"]) + len(refs["calibration"]), "val lineage")
    extra = [r for r in refs["val"] if r["image"] not in known]
    old = {k: hits(extra, split.index(refs[k])) for k in ("site", "calibration")}
    old["train"] = hits(extra, train)
    seq = read(BASE / "rc6-rc7-20261227/seq-1/index.json", ANCHORS["seq"])["labelled"]
    split.check(all(r["sha"] in val for r in seq), "sequence IDs")
    stats["validation"] = dict(total=len(val), extra=panel_counts(extra), sequence_rows=len(seq),
                               hits={k: tally(v) for k, v in old.items()},
                               no_hits=len(extra) - len(set().union(*old.values())))
    neg = read(RC8 / "negcal1/ready.json", policy["background"])
    dev = list(read(RC8 / "devboards1/sources.jsonl", neg["source"]))
    weak = list(read(RC8 / "negcal1/negative.jsonl", neg["images"]))
    features = read(ARM / "features/ready.json", policy["features"])
    bg = list(read(ARM / "features/background.jsonl", features["outputs"]["background"]["digest"]))
    split.check(neg["role"] == "calibration_only" and set(unique(bg)) == set(unique(weak))
                and all(r["weak"] and r["role"] == "dev" and r["reviewer"] == "assistant_visual"
                        and not r["labels"]["front"] and r["sha"] == dev[r["index"]]["sha"]
                        for r in weak), "background is weak calibration only")
    refs["negative"] = [make_key(r) for r in weak]
    stats["weak_background"] = panel_counts(refs["negative"])
    refs["dev"] = [make_key(r) for r in dev]
    frozen = read(RC8 / "frozen1/frozen.json", native["pool"])
    for k in ("train", "test"):
        refs["roads_" + k] = [make_key(r) for r in read(RC8 / "frozen1" / (k + ".jsonl"), frozen[k]["sha"])]
    heads = read(RC10 / "heads1/frozen.json", policy["face"])
    context = read(RC8 / "wide2/ready.json", heads["context"])
    refs["head"] = [make_key(r) for r in read(RC8 / "wide2/sources.jsonl", context["sources"])]
    stats["training"] = dict(rows=len(refs["train"]), weak=data["kinds"]["weak"],
                             negatives=data["kinds"]["negative"], rc11_sim=rc11["count"])
    return refs, panels["ground_truth"], groups["fleet"]


def legacy_data(read, stats, gt_pin, refs):
    gt = read(RC8 / "gt02/complete.json", gt_pin)
    labels, status, reserved = [], Counter(), {}
    for r in read(RC8 / "gt02/ledger.jsonl", gt["ledger"]):
        status[r["status"]] += 1
        labels.append(make_key(r))
        if r["status"] == "val" and not r["prior"]:
            reserved[r["sha"]] = r["path"]
    discarded = [r for r in read(BR_TH / "full-gt/excluded.jsonl", ANCHORS["old_exclusions"])
                 if r["split"] == "val"]
    known = set(unique(discarded))
    split.check(known <= reserved.keys(), "reserved XML lineage")
    quarantine = read(OLD / "overseas_quarantine.json", ANCHORS["quarantine"])
    earlier = Counter(quarantine[reserved[sid]] for sid in reserved.keys() - known)
    empty = read(RC8 / "empty1/frozen.json", ANCHORS["empty"])
    split.check(empty["training_only"], "unverified empty XML")
    stats["xml"] = dict(status=status, country=country_counts(labels), train_only_empty=empty["size"],
                        reserved_reasons=Counter(r["reason"] for r in discarded), v3_quarantine=earlier)
    refs["xml"] = labels
    selected = read(OLD / "sources.json", ANCHORS["old_xml"])["selected"]
    refs["xml_v3"] = [make_key(dict(v, sha=k)) for k, v in selected.items()]
    diag = read(OLD / "ro-diagnostic.json", ANCHORS["ro"])
    refs["ro_v3"] = [make_key(dict(country="RO", sha=k, source=v["path"])) for k, v in diag.items()]
    stats["ro_diagnostics"] = dict(days=Counter(r["date"] for r in refs["ro_v3"]),
                                   regions=Counter(x["subset"] for r in diag.values() for x in r["refs"]))
    inventory = read(RC8 / "folder_inventory.json", ANCHORS["inventory"])["RO"]
    dates = {s for folder, items in inventory.items() if folder.endswith("/RO")
             for s in items if re.fullmatch(r"20\d{6}", s)}
    used = {r["date"] for r in refs["native"] if r["country"] == "RO"}
    stats["ro_dates"] = dict(inventory=sorted(dates), native=sorted(used),
                             other=sorted(dates - used - {"20260916"}))
    refs["rc3"] = []
    old_test = []
    for cc in ("BR", "TH"):
        for v in read(BR_TH / cc / "index.jsonl", ANCHORS[cc]):
            if "ns" not in v:
                split.check("error" in v and "sha" not in v, "missing road lineage")
                continue
            row = make_key(dict(v, country=cc, source=v["path"], time=v["ns"] / 1e9))
            (old_test if v["split"] == "holdout" else refs["rc3"]).append(row)
    stats["challenge_regions"] = Counter(r["kind"] for r in read(BR_TH / "challenge.json", ANCHORS["challenge"]))
    return old_test


def early_panel(read, stats, refs):
    report = read(STAGE / "native-report.json", ANCHORS["early_scores"])
    pins = report["fit"]["pins"]
    labels = read(STAGE / "review.json", pins["review.json"])
    splits = read(STAGE / "split.json", pins["split.json"])
    raw = b"".join(metadata(STAGE / "pool-1" / cc / "sources.jsonl") for cc in COUNTRIES)
    split.check(split.digest(raw) == ANCHORS["early_sources"], "early sources")
    sources = unique([json.loads(s) for s in raw.splitlines()])
    split.check(sources.keys() == splits.keys() and not report["fit"]["approved"], "early split")
    rows = []
    for x in report["rows"]:
        src = x["source"]
        split.check(src == sources[src["sha"]] and splits[src["sha"]] == "test"
                    and src["country"] + str(src["index"]) == x["name"]
                    and x["labels"] == labels[x["name"]], "early evaluation linkage")
        rows.append(make_key(dict(src, labels=x["labels"])))
    split.check(len({r["image"] for r in rows}) == len(rows) == len(labels), "early duplicates")
    core = ("train", "val", "native", "external", "site", "calibration")
    conflicts = hits(rows, split.index(r for k in core for r in refs[k]))
    remaining = [r for r in rows if r["name"] not in conflicts]
    ro = [r for r in rows if r["country"] == "RO"]
    stats["early"] = dict(pool=Counter(splits.values()), test=panel_counts(rows), ro=panel_counts(ro),
                          conflicts=tally(conflicts), outside_core=panel_counts(remaining),
                          ro_conflicts=tally({r["name"]: conflicts.get(r["name"], []) for r in ro}))
    refs["early"] = [make_key(v) for v in sources.values()]
    reviewed = {r["image"] for r in rows}
    unreviewed = [v for sid, v in sources.items() if splits[sid] == "test" and sid not in reviewed]
    development = [make_key(v) for sid, v in sources.items() if splits[sid] != "test"]
    return unreviewed, development, rows


def fleet_rows(read, stats, pin):
    lock = read(FLEET / "lock1/lock.json", pin)
    frozen = unique(list(read(FLEET / "lock1/sample.jsonl", lock["manifest"])))
    flags = unique(list(read(FLEET / "lock1/exclusions.jsonl", lock["exclusions"])))
    capture = read(FLEET / "sample1/captured.json", lock["capture"])
    scored = read(FLEET.parent / "raw-evidence/active1/ready.json", ANCHORS["fleet_scores"])
    review = read(FLEET / "zoom1/ready.json", ANCHORS["fleet_review"])
    coordinates = read(FLEET / "coordinates.json", review["coords"])
    split.check(scored["pool"] == pin == review["pool"] and scored["count"] == len(frozen)
                and lock["role"] == "test" and review["review"] == "assistant_visual"
                and not review["approved"] and set(coordinates) == set(map(str, range(len(frozen)))),
                "historical fleet exposure")
    raw = []
    for cc, meta in sorted(capture["counts"].items()):
        split.check(re.fullmatch("[A-Z]{2}", cc), "country")
        rows = list(read(FLEET / "sample1" / cc / "raw.jsonl", meta["checked"]))
        split.check(len(rows) == meta["count"] and all(
            v["country"] == cc and v["index"] == i and v["role"] == "test"
            and v["path"] == str(FLEET / "sample1" / cc / (str(i) + ".jpg"))
            for i, v in enumerate(rows)), "raw index")
        raw.extend(rows)
    split.check(unique(raw).keys() == flags.keys() and len({r["pixel"] for r in raw}) == len(raw)
                and len({r["packet"] for r in raw}) == len(raw), "fleet identity")
    split.check(frozen.keys() == {k for k, r in flags.items() if r["outcome"] == "frozen"}, "fleet split")
    reserve = []
    for v in raw:
        sid = v["sha"]
        split.check(v["country"] == flags[sid]["country"], "country mismatch")
        if sid in frozen:
            split.check(all(frozen[sid][k] == x for k, x in v.items()), "changed fleet row")
        elif flags[sid]["outcome"] == "reserve" and v["country"] in COUNTRIES:
            reserve.append(v)
    stats["fleet"] = dict(outcomes=Counter(r["outcome"] for r in flags.values()),
                          reviewed=country_counts(frozen.values()), reserve=country_counts(reserve),
                          unknown=sum(v == "?" for v in coordinates.values()),
                          no_marks=sum(v == "-" for v in coordinates.values()))
    return list(frozen.values()), reserve


def road_key(v):
    row = make_key(v)
    src = v["source"].upper()
    split.check("2M" in src and "8M" not in src and row["recording"] and row["vehicle"]
                and row["time"] is not None, "missing 2M/vehicle/time lineage")
    row["index"] = v["index"]
    if row["country"] == "RO":
        split.check(row["date"], "missing RO collection date")
    row["blocked_day"] = row["country"] == "RO" and "20260916" in (row["date"], v.get("folder"), v.get("day"))
    return row


def select(rows, hard, past):
    """Allow recording-prefix reuse only in the explicitly declared old stress tests."""
    blocked = hits(rows, hard)
    history = hits(rows, past)
    keep = []
    for row in rows:
        sid = row["name"]
        reasons = set(history.get(sid, []))
        if row["blocked_day"] or sid in blocked or reasons - {"recording"}:
            continue
        gaps = [split.nearest(ref[1], row, attr) for ref in (hard, past)
                for attr in ("vehicle", "country")]
        measured = [t for t in gaps if t is not None]
        if row["time"] is None or not measured:
            continue
        keep.append(dict(country=row["country"], sha=row["image"], index=row["index"],
                         group=split.digest(row["recording"].encode()), min_gap_s=round(min(measured), 6)))
    keep.sort(key=lambda r: (r["country"], r["index"]))
    fresh = [r for r in keep if r["sha"] not in history]
    return keep, dict(hard=tally(blocked), past=tally(history), selected=country_counts(keep),
                      recordings=len({x["group"] for x in keep}), no_reused_recording=country_counts(fresh),
                      over_121=country_counts(x for x in keep if x["min_gap_s"] > 121),
                      over_600=country_counts(x for x in keep if x["min_gap_s"] > 600))


def audit():
    stats = {}
    read = Reader()
    refs, gt_pin, fleet_pin = reference_data(read, stats)
    past = legacy_data(read, stats, gt_pin, refs)
    remaining, development, reviewed = early_panel(read, stats, refs)
    frozen, reserve = fleet_rows(read, stats, fleet_pin)
    rows = [road_key(v) for v in reserve]
    fleet = [road_key(v) for v in frozen]
    stats["hits_by_source"] = {k: tally(hits(rows, split.index(group)))
                               for k, group in dict(refs, fleet=fleet, rc3_holdout=past).items()}
    hard = split.index(v for group in refs.values() for v in group)
    old, stats["previously_scored"] = select(
        [v for v in fleet if v["country"] in COUNTRIES], hard, split.index(past))
    pressure, stats["pressure"] = select(rows, hard, split.index(fleet + past))
    # Different contract from the 378: these are old test-pool rows, never part of that whitelist.
    # Hold all RC3 and train/dev recordings out, including the same stage's own 172 train/dev rows.
    del hard
    related = fleet + reviewed + refs["native"] + refs["roads_test"]
    refs["early"] = development
    refs["rc3_holdout"] = past
    others = split.index(v for k, group in refs.items() if k not in ("native", "roads_test") for v in group)
    additional, stats["early_unreviewed"] = select(
        [road_key(v) for v in remaining], others, split.index(related))
    return dict(schema=1, pins=read.pins, anchors=ANCHORS, summary=stats, independent_truth=[],
                previously_scored=old, pressure=pressure, early_unreviewed=additional)


def shortlist(report, early_four=False):
    if early_four:
        return [v for v in report["early_unreviewed"] if v["country"] in ("AT", "CZ", "RO", "SK")]
    return report["pressure"]


def verify_list(rows, size, expected):
    split.check(isinstance(rows, list) and len(rows) == size, "reserve size")
    split.check(len(unique(rows)) == len({(r["country"], r["index"]) for r in rows}), "duplicate index")
    for r in rows:
        split.check(set(r) == {"country", "sha", "group", "index", "min_gap_s"}
                    and r["country"] in COUNTRIES and type(r["index"]) is int and r["index"] >= 0
                    and split.sha(r["group"]) and r["min_gap_s"] > 120, "reserve contract")
    split.check(split.digest(encode(rows)) == expected, "reserve list drift")


def verify(report):
    split.check(report["schema"] == 1 and report["anchors"] == ANCHORS
                and report["independent_truth"] == [], "unapproved evidence")
    verify_list(shortlist(report), 378, RESERVE_SHA)
    verify_list(shortlist(report, True), 40, EARLY_SHA)
    old = unique(report["previously_scored"])
    pressure = unique(report["pressure"])
    additional = unique(report["early_unreviewed"])
    split.check(old.keys().isdisjoint(pressure) and additional.keys().isdisjoint(old.keys() | pressure.keys()),
                "old evaluation reuse")
    stats = report["summary"]
    split.check(stats["pressure"]["selected"] == country_counts(report["pressure"])
                and stats["previously_scored"]["selected"] == country_counts(old.values())
                and stats["early_unreviewed"]["selected"] == country_counts(additional.values())
                and stats["validation"]["no_hits"] == 0, "inconsistent totals")
    split.check(split.digest(encode(report)) == REPORT_SHA, "audit evidence drift")


def remote_source():
    # Reuse only the split primitives; do not send P1 or blind-set readers to the host.
    import inspect
    methods = (split.check, split.digest, split.sha, split.normalized, split.timestamp, split.key,
               split.index, split.nearest, split.conflicts)
    prelude = ("import bisect, sys, re\nfrom collections import defaultdict\n"
               "from pathlib import PurePosixPath\n"
               "HEX = re.compile(%r)\nYEAR = %r\nGUARD_S = %r\n" %
               (split.HEX.pattern, split.YEAR, split.GUARD_S))
    library = "\n".join(inspect.getsource(f) for f in methods)
    return (prelude + library + "\nsplit = sys.modules[__name__]\n").encode() + Path(__file__).read_bytes()


def local_file(name, create=False):
    # The only permitted export directory is the private sibling of this ADLoop worktree.
    import ctypes
    split.check(re.fullmatch("[A-Za-z0-9_-]+[.]json", name), "use a JSON basename")
    split.check(not re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])[.]json", name), "device name")
    folder = Path(__file__).absolute().parents[2] / "rc11-private" / "unused"
    split.check(os.name == "nt" and folder.drive.lower() == "c:"
                and ctypes.windll.kernel32.GetDriveTypeW(folder.anchor) == 3, "fixed local disk required")
    path = folder / name
    for p in reversed((path, *path.parents)):
        if p.exists():
            split.check(not p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, "link rejected")
    split.check(path.resolve() == path, "redirected output")
    if create:
        folder.mkdir(exist_ok=True)
        split.check(not path.exists(), "will not overwrite")
    return path


def main():
    if __file__ == "<stdin>":
        sys.stdout.buffer.write(encode(audit()))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--ssh-report", metavar="NEW.json")
    modes.add_argument("--verify", metavar="REPORT.json")
    parser.add_argument("--early-four", action="store_true", help="select first-stage AT/CZ/RO/SK only")
    dest = parser.add_mutually_exclusive_group()
    dest.add_argument("--export", metavar="NEW_LIST.json")
    dest.add_argument("--compare", metavar="LIST.json")
    args = parser.parse_args()
    target = local_file(args.ssh_report or args.verify, bool(args.ssh_report))
    if args.ssh_report:
        cmd = ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
               "-o", "ConnectTimeout=8", "root@10.2.248.34", "/opt/ad_mining/venv/bin/python -I -B -S -"]
        raw = subprocess.run(cmd, input=remote_source(), stdout=subprocess.PIPE, check=True, timeout=180).stdout
    else:
        raw = target.read_bytes()
    report = json.loads(raw)
    verify(report)
    rows = shortlist(report, args.early_four)
    payload = encode(rows)
    if args.compare:
        split.check(local_file(args.compare).read_bytes() == payload, "private list does not match")
    if args.ssh_report:
        with target.open("xb") as out:
            out.write(raw)
    if args.export:
        with local_file(args.export, True).open("xb") as out:
            out.write(payload)
    print(json.dumps(dict(report=split.digest(raw), list_sha256=split.digest(payload),
                          countries=country_counts(rows)), sort_keys=True))


if __name__ == "__main__":
    main()
