"""Frozen local-only 2M road pool for TSR front-face recovery. No model-based test selection."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
import json
import os
from pathlib import Path
import re
import struct

from tsr_native_sample import (BASE, COUNTRIES, VEHICLES, candidates, extract, nearest, sha)
from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS, checked

# Ordered at source level, before inspecting a prediction. First column train, second blind.
DAYS = {
    "ID": ("8/20260819 8/20260822 8/20260829 11/20261110 11/20261114 11/20261117 12/20261208",
           "11/20261120 11/20261121 11/20261123 12/20261201 12/20261204 12/20261205"),
    "RO": ("", "20260929 20260918 20260915 20260917 20260921 20260919"),
    "DE": ("2026/6/20260625 2026/6/20260626 2026/7/20260720 2026/7/20260721 2026/10/20261003",
           "2026/11/20261104 2026/11/20261126 2026/10/20261031"),
    "BR": ("20260907 20260908 20260909 20260910 20260912 20260914 20260917",
           "20260919 20260921 20260925 20260928 20260929"),
    "TH": ("20260708 20260711 20260715 20260721 20260730 20260803 20260806 20260811 20260815",
           "20260825 20260826 20260830 20260903"),
    "RU": ("9/20260922 9/20260924 9/20260925 10/20261008 10/20261016",
           "10/20261024 10/20261027 10/20261028 10/20261029"),
    "AT": ("20260904 20260907", "20261002 20261003 20261031"),
    "CZ": ("2026/20260728", "2026/20260729"),
    "SK": ("20260907", "20260908 20260909"),
}
SPLIT = "d6818bd0373f3079b392460673e606a1529f6629439ebf6a17a41af0987b53db"


def identity(cc, source, stamp):
    nominal = re.search(r"/(2026[0-9]{4})", str(source))[1]
    actual = datetime.fromtimestamp(stamp, timezone(timedelta(hours=8))).strftime("%Y%m%d")
    return [(cc, "folder", nominal), (cc, "clock", actual)]


def exclusion(v3, rc4, native):
    clocks = defaultdict(list)
    blocked = set()
    days = {}
    for path, _, key in map(json.loads, checked(v3, "copies.jsonl", PINS["copies.jsonl"]).splitlines()):
        cc = Path(path).parts[1] if path.count("/") > 1 else "ID"
        clocks[cc].append(float(Path(path).stem))
        blocked.add(key)
    for rs in json.loads(checked(v3, "holdout-all/test.json", PINS["holdout-all/test.json"])).values():
        blocked.update(r["sha"] for r in rs)
    for cc in ("BR", "TH"):
        for row in map(json.loads, (rc4/cc/"index.jsonl").read_bytes().splitlines()):
            if "error" in row:
                continue
            clocks[cc].append(row["ns"]/1e9)
            blocked.update((row["sha"], row["packet"]))
            role = "test" if row["split"] == "holdout" else row["split"]
            for k in identity(cc, row["path"], row["ns"]/1e9):
                if days.setdefault(k, role) != role:
                    days[k] = "blocked"
    for key, row in json.loads((v3/"ro-diagnostic.json").read_bytes()).items():
        blocked.add(key)
        m = re.search(r"_(\d{13})_13_", row["path"])
        if m:
            clocks["RO"].append(int(m[1])/1000)
    sp = json.loads(checked(native, "split.json", SPLIT))
    for cc in COUNTRIES:
        for r in map(json.loads, (native/"pool-1"/cc/"sources.jsonl").read_bytes().splitlines()):
            role = sp[r["sha"]]
            for k in identity(cc, r["source"], r["time"]):
                if days.setdefault(k, role) != role:
                    days[k] = "blocked"
            blocked.update((r["source_sha"], r["pixel_sha"], r["sha"]))
            clocks[cc].append(r["time"])
    return {cc: sorted(v) for cc, v in clocks.items()}, blocked, days


def collect(v3, rc4, native, dest, countries=None):
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    if not os.statvfs(BASE).f_flag & os.ST_RDONLY:
        raise ValueError("Read-only logs_new required")
    clocks, blocked, days = exclusion(v3, rc4, native)
    summary = {}
    for cc in DAYS:
        if countries and cc not in countries:
            continue
        root = VEHICLES[cc]
        if cc in ("ID", "RU"):
            root = root.parent
        for part, role in [(1, "test"), (0, "train")]:
            if role == "train" and cc == "RO":
                continue
            paths = [root / x for x in DAYS[cc][part].split()]
            queue = [iter(candidates(p)) for p in paths if p.is_dir()]
            stats = Counter()
            used = []
            folder = dest/role/cc
            folder.mkdir(parents=True)
            limit = (120 if cc in ("ID", "RO") else 64) if part else (320 if cc == "ID" else 180)
            with (folder/"sources.jsonl").open("xb") as log:
                while queue and len(used) < limit and stats["attempt"] < 4*limit:
                    group = queue.pop(0)
                    src = next(group, None)
                    if src is None:
                        continue
                    queue.append(group)
                    stats["attempt"] += 1
                    if src.is_symlink() or "8m" in str(src).lower():
                        continue
                    src.resolve(strict=True).relative_to(root.resolve(strict=True))
                    if not os.statvfs(src).f_flag & os.ST_RDONLY:
                        raise ValueError("Unverified input")
                    try:
                        path, t, n, im, packet = extract(src)
                    except (OSError, ValueError, struct.error, RuntimeError, cv2.error):
                        stats["unreadable"] += 1
                        continue
                    if im is None or im.shape != (1080, 1920, 3) or not 1.7e9 < t < 1.9e9:
                        stats["invalid"] += 1
                        continue
                    keys = identity(cc, path, t)
                    if any(days.get(k, role) != role for k in keys):
                        stats["conflict"] += 1
                        continue
                    margin = nearest(clocks[cc], t)
                    if margin < 120 or any(abs(t-a) < 30 for a in used):
                        stats["time"] += 1
                        continue
                    if src.is_file():
                        ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 96])
                        if not ok:
                            raise ValueError("jpeg")
                        binary = buf.tobytes()
                    else:
                        binary = path.read_bytes()
                        if sha(binary) != packet:
                            raise ValueError("file changed")
                    key = sha(binary)
                    pixel = sha(cv2.resize(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY),
                                           (64, 36), interpolation=cv2.INTER_AREA).tobytes())
                    if {key, packet, pixel} & blocked:
                        stats["duplicate"] += 1
                        continue
                    for k in keys:
                        days[k] = role
                    blocked.update((key, packet, pixel))
                    idx = len(used)
                    (folder/(str(idx)+".jpg")).write_bytes(binary)
                    row = dict(country=cc, split=role, source=str(path), time=t, index=idx, frame=n,
                               sha=key, pixel_sha=pixel, source_sha=packet, margin_s=round(margin, 2))
                    log.write((json.dumps(row, sort_keys=True)+"\n").encode())
                    log.flush()
                    used.append(t)
                    stats["kept"] += 1
            clocks[cc] = sorted(clocks[cc]+used)
            summary[cc+"-"+role] = dict(stats)
            print(cc, role, stats, flush=True)
    (dest/"complete.json").write_text(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("v3", "rc4", "native", "out"):
        p.add_argument(arg, type=Path)
    p.add_argument("--countries", nargs="+", choices=COUNTRIES)
    a = p.parse_args()
    if a.out.name in ("", ".", ".."):
        raise ValueError("fresh destination required")
    dest = local_root(a.out.parent)/a.out.name
    dest.mkdir()
    collect(local_root(a.v3), local_root(a.rc4), local_root(a.native), local_root(dest), a.countries)
