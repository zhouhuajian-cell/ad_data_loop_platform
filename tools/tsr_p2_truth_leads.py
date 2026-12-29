"""Read-only RO delivery and TSR annotation filename audit. No truth issuance."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path, PurePosixPath

PIN = "82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70"
JOB = "890de4a3a0d44535826c9caf53492da4"
DELIVERY = Path("/data/tsr_p0_runs/ro-p1-890de4a3-20261229/RO-890de4a3-P1/delivery")
SOURCE = Path("/opt/ue5_releases/tsr-countries-20261228/ro/sources.json")
ARCHIVE = Path("/mnt/done_data_new/05_tlts/TLTS_overseas/ocr_overseas_label_done")
RUNS = Path("/data/models/tsr_sign_global/runs")
TIME = re.compile(r"(?<!\d)(\d{10})(?:[._-]?(\d{3})(?:\d{3}){0,2})?(?!\d)")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check(ok):
    if not ok:
        raise ValueError("inconsistent evidence or limit exceeded")


def read(path, hashes, pin=None):
    check(not path.is_symlink() and path.stat().st_size <= 100_000_000)
    data = path.read_bytes()
    h = digest(data)
    check(pin is None or h == pin)
    hashes.append(h)
    return json.loads(data)


def cohort(frames, tasks, paths, size=1060):
    cameras = {r["frame_id"]: r["camera"] for r in frames}
    check(len(cameras) == len(frames) == len(tasks) == size)
    lookup = {digest(s.encode()): PurePosixPath(s) for s in paths}
    check(len(lookup) == len(paths))
    result = {}
    for row in tasks:
        key = row["frame_id"]
        path = lookup[row["path_sha256"]]
        ms = row["timestamp_ms"]
        check(key in cameras and row["source_job"] == JOB)
        check([s for s in path.parts[:-1] if s.startswith("cam_")] ==
              [row["camera"]] == [cameras[key]])
        check(re.fullmatch(r"\d+_(\d{13})_\d+_\d+", path.stem) is not None
              and int(path.stem.split("_")[1]) == ms and ms not in result)
        result[ms] = (key, path)
    check(len(set(cameras) & {v[0] for v in result.values()}) == size)
    return result


def compare(target, entries):
    ids = {key: ms for ms, (key, _) in target.items()}
    stems = {path.stem.lower(): ms for ms, (_, path) in target.items()}
    seconds = {}
    for ms in target:
        seconds.setdefault(ms // 1000, set()).add(ms)
    hits = {k: set() for k in ("id", "stem", "ms", "second", "ms_camera")}
    counts = Counter()
    offsets = []
    fingerprint = hashlib.sha256()
    for key, name in entries:
        counts["rows"] += 1
        fingerprint.update(json.dumps([key, name]).encode() + b"\n")
        path = PurePosixPath(name)
        stem = path.stem.lower()
        for token in (key, stem):
            if token in ids:
                hits["id"].add(ids[token])
        if stem in stems:
            hits["stem"].add(stems[stem])
        stamps = TIME.findall(stem)
        counts["parsed"] += bool(stamps)
        counts["with_ms"] += any(frac for _, frac in stamps)
        for sec, frac in stamps:
            hits["second"].update(seconds.get(int(sec), ()))
            ms = int(sec + frac)
            if frac and int(sec) in seconds:
                offsets.extend(abs(t - ms) for t in seconds[int(sec)])
                counts["same_second_tokens"] += 1
                counts["ru_tokens"] += "RU" in path.parts
            if frac and ms in target:
                hits["ms"].add(ms)
                if any(c.startswith("cam_") and c in path.parts for c in target[ms][1].parts):
                    hits["ms_camera"].add(ms)
    if offsets:
        counts.update(min_delta_ms=min(offsets), max_delta_ms=max(offsets))
    return dict(counts, fingerprint=fingerprint.hexdigest(),
                frames={k: len(v) for k, v in hits.items()})


def directories(root, pattern):
    for path in sorted(root.iterdir()):
        if re.fullmatch(pattern, path.name) and not path.is_symlink() and path.is_dir():
            yield path


def annotations(root, stats):
    for batch in directories(root, r"\d{8}_overseas_tsr[_-][A-Z]{2}_\d+"):
        stats["batches"] += 1
        stats["hyphen"] += "tsr-" in batch.name
        stats["RO"] += "_RO_" in batch.name or "-RO_" in batch.name
        country = re.search(r"tsr[_-]([A-Z]{2})_", batch.name)[1]
        base = batch / "annotation_txt" / country / "img_txt_1"
        check(base.resolve() == base)
        for period in directories(base, "day|night"):
            for group in directories(period, r"[A-Za-z0-9_-]+"):
                stats["groups"] += 1
                check(stats["groups"] <= 1600)
                for item in sorted(group.iterdir()):
                    if item.suffix.lower() == ".txt":
                        stats["names"] += 1
                        check(stats["names"] <= 350000)
                        yield "", item.relative_to(root).as_posix()


def main():
    hashes = []
    truth = DELIVERY / "truth"
    summary = read(truth / "summary.json", hashes)
    print(json.dumps(dict(verified=summary["verified"], formal=len(summary["formal"]),
                          gaps=summary["gaps"], extra=len(set(x.name for x in truth.iterdir())
                          - {"summary.json", "gaps.json", "tasks"}))), flush=True)
    manifest = read(DELIVERY / "packages" / PIN / "manifest.json", hashes, PIN)
    tasks = read(truth / "tasks/frames.json", hashes)
    gaps = read(truth / "gaps.json", hashes)
    paths = read(SOURCE, hashes)
    check(len(paths) == 24715)
    target = cohort(manifest["frames"], tasks, paths)
    stats = Counter()
    report = dict(frames=len(target), gap_overlap=len({r["frame_id"] for r in gaps}
                  & {k for k, _ in target.values()}), batches=stats,
                  annotation=compare(target, annotations(ARCHIVE, stats)), indexes=[])
    for file in sorted(RUNS.glob("*/sources.json")):
        data = read(file, hashes)
        records = data.get("selected", data)
        report["indexes"].append(compare(target, ((k, records[k]["path"]) for k in sorted(records))))
    print(json.dumps(dict(report, hashes=hashes), sort_keys=True))


if __name__ == "__main__":
    main()
