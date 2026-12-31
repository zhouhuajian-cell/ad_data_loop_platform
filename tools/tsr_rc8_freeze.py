"""Freeze the RC8 raw-camera sample before any test ranking or threshold selection."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json

from tsr_country import digest
from tsr_native_sample import COUNTRIES, nearest
from tsr_rc3_local import local_root
from tsr_rc4_full import encode
from tsr_rc4_tiles import checked
from tsr_rc8_roads import VEHICLES, exclusion, identity
from tsr_rc8_gt import new_dir, VERSION


def records(roots, clocks, blocked, days):
    accepted = defaultdict(list)
    sources = set()
    for root in roots:
        summary = json.loads((root/"complete.json").read_bytes())
        for k, vals in sorted(summary.items()):
            cc, split = k.split("-")
            if cc not in COUNTRIES or split not in ("train", "test") or (cc=="RO" and split!="test"):
                raise ValueError("unsupported road sample")
            manifest = root/split/cc/"sources.jsonl"
            entries = list(map(json.loads, manifest.read_bytes().splitlines()))
            if len(entries) != vals.get("kept", 0):
                raise ValueError("incomplete road manifest")
            for n, r in enumerate(entries):
                if (r["country"], r["split"], r["index"]) != (cc, split, n):
                    raise ValueError("changed road sample")
                source = Path(r["source"])
                vehicle = VEHICLES[cc].parent if cc in ("RU", "ID") else VEHICLES[cc]
                source.relative_to(vehicle)
                if (".." in source.parts or "8m" in str(source).lower() or "2m" not in str(source).lower()
                        or r["source"] in sources):
                    raise ValueError("not a unique 2M reference")
                sources.add(r["source"])
                ids = {r[k] for k in ("sha", "source_sha", "pixel_sha")}
                if blocked & ids:
                    raise ValueError("road content reused")
                blocked.update(ids)
                if nearest(clocks[cc], r["time"]) < 120 or r["margin_s"] < 120:
                    raise ValueError("overlapping historical scene")
                for key in identity(cc, r["source"], r["time"]):
                    if days.setdefault(key, split) != split:
                        raise ValueError("shared date")
                if any(abs(t-r["time"]) < (30 if prior==split else 120) for prior,t in accepted[cc]):
                    raise ValueError("temporal duplicate")
                accepted[cc].append((split, r["time"]))
                path = manifest.parent/(str(n)+".jpg")
                checked(root, path, r["sha"])
                yield dict(r, path=str(path), name=cc+str(n))


def freeze(roots, v, w, j, out):
    pools = defaultdict(list)
    for row in records(roots, *exclusion(v, w, j)):
        pools[row["split"]].append(row)
    info = dict(version=VERSION, sources={}, manual_required=True, approved=[])
    for split, countries in (("train", set(COUNTRIES)-{"RO"}), ("test", set(COUNTRIES))):
        by_country = Counter(r["country"] for r in pools[split])
        names = {r["name"] for r in pools[split]}
        if len(names) != len(pools[split]) or set(by_country) != countries:
            raise ValueError("incomplete or duplicate country pool")
        file = out/(split+".jsonl")
        file.write_bytes(b"".join(encode(r) for r in pools[split]))
        info[split] = dict(counts=by_country, sha=digest(file))
    for root in roots:
        info["sources"][root.name] = digest(root/"complete.json")
    (out/"frozen.json").write_bytes(encode(info))
    print(info)
    print(digest(out/"frozen.json"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("v3", "rc4", "native", "out"):
        p.add_argument(k, type=Path)
    p.add_argument("roots", nargs="+", type=Path)
    a = p.parse_args()
    freeze(list(map(local_root, a.roots)), local_root(a.v3), local_root(a.rc4),
           local_root(a.native), new_dir(a.out))
