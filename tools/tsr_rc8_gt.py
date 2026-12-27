"""RC8 -- immutable source ledger, conservative GT salvage and native detail views."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import heapq
import io
import json
import math
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image

from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import COUNTRIES, PINS, checked, sha, tile_labels
from tsr_rc4_full import bounded, parse, encode
from tsr_rc5_detector import DATA, check_manifest
from tsr_native_sample import nearest

VERSION = "tsr-front-4.0-rc8"
QUARANTINE = "652ee72fc6e8886e41c9517ce7e0cf7a2cfcf1ccfa2b6b93f43076fe66ea6857"
MARGIN = 16


def new_dir(name):
    if name.name in ("", ".", ".."):
        raise ValueError("fresh destination required")
    dest = local_root(name.parent)/name.name
    dest.mkdir()
    return local_root(dest)


def contains(outer, inner):
    x, y, u, b = outer
    l, t, r, v = inner
    return x <= l and y <= t and u >= r and b >= v


def intersects(a, b):
    x, y, u, d = a
    l, t, r, v = b
    return x < r and l < u and y < v and t < d


def pad(box, margin):
    x, y, u, b = box
    return x-margin, y-margin, u+margin, b+margin


def carve(view, anchor, objects, blocked, minimum=144):
    """Largest retained rectangle around anchor without a partial or ignored object."""
    todo = []
    visited = set()

    def push(rect):
        l, t, r, b = rect
        if (rect in visited or not contains(rect, anchor)
                or min(r-l, b-t) < minimum or max(r-l, b-t) < 2*minimum):
            return
        visited.add(rect)
        heapq.heappush(todo, (-(r-l)*(b-t), rect))

    push(tuple(view))
    for _ in range(384):
        if not todo:
            break
        _, rect = heapq.heappop(todo)
        cut = next((box for box in blocked if intersects(rect, box)), None)
        if cut is None:
            cut = next((obj for obj in objects if intersects(rect, obj)
                        and not contains(rect, obj)), None)
        if cut is None:
            l, t, r, b = rect
            if max(r-l, b-t) <= 4*min(r-l, b-t):
                return rect
            # Shrink an unwieldy narrow strip along its longer axis.
            left, top, right, bottom = anchor
            if r-l > b-t:
                width = 3*(b-t)
                l = max(l, min(round((left+right-width)/2), r-width))
                push((l, t, l+width, b))
            else:
                height = 3*(r-l)
                t = max(t, min(round((top+bottom-height)/2), b-height))
                push((l, t, r, t+height))
            continue
        x, y, u, v = cut
        l, t, r, b = rect
        push((l, t, math.floor(x), b))
        push((l, t, r, math.floor(y)))
        push((math.ceil(u), t, r, b))
        push((l, math.ceil(v), r, b))
    return None


def window(size, box, target=30):
    x, y, u, b = box
    w, h = size
    # Match the unscaled traffic scene, then enlarge only at the model input.
    width = min(w, max(512, min(1536, round(min(u-x, b-y)*1536/target))))
    height = min(h, max(320, round(width*.70)))
    l = max(0, min(w-width, round((x+u-width)/2)))
    t = max(0, min(h-height, round((y+b-height)/2)))
    return l, t, l+width, t+height


def safe_views(size, boxes, uncertain, anchors, limit, zoom):
    obs = [b[1:] for b in boxes]
    blocked = [pad(b, MARGIN) for b in uncertain]
    covered = set()
    for idx in anchors:
        if idx in covered:
            continue
        box = obs[idx]
        if any(intersects(box, b) for b in blocked):
            continue
        view = window(size, box) if zoom else (0, 0, *size)
        rect = carve(view, box, obs, blocked)
        if rect is None:
            continue
        if rect == (0, 0, *size) and zoom:
            continue
        lines = tile_labels(boxes, rect)
        ids = [i for i, b in enumerate(obs) if contains(rect, b)]
        if (not lines or len(lines) != len(ids) or idx not in ids
                or any(intersects(rect, b) for b in blocked)):
            raise ValueError("cut or unaccounted annotation")
        yield rect, lines, ids
        covered.update(ids)
        limit -= 1
        if limit == 0:
            return


def inspect(raw, item):
    key, cc, rel, xml_sha, prior, reason, quarantine = item
    xml = checked(raw, rel.with_suffix(".xml"), xml_sha)
    jpg = checked(raw, rel, key)
    result = dict(sha=key, country=cc, path=str(rel), xml_sha=xml_sha, prior=prior,
                  status=reason, views=[], anchors=[])
    if reason != "train":
        return result
    with Image.open(io.BytesIO(jpg)) as im:
        if im.format != "JPEG" or im.getexif().get(274, 1) != 1 or not jpg.endswith(b"\xff\xd9"):
            result["status"] = "invalid_image"
            return result
        size = im.size
        try:
            pos, unknown = parse(xml, size)
        except (ValueError, KeyError, ET.ParseError) as err:
            if "full" in prior:
                raise ValueError("legacy positive no longer verifies") from err
            result["status"] = "ambiguous_annotation"
            result["issue"] = str(err)[:96]
            return result
        result.update(size=size, pos=len(pos), uncertain=len(unknown))
        if "full" not in prior:
            # Recover clean regions of mixed or boundary-truncated scenes only.
            mixed = any(o.get("labelType","").upper()=="QPOS" for o in
                        ET.fromstring(xml).findall(".//TrafficSign/Object"))
            result["mixed"] = mixed
            tiny = quarantine == "small_only"
            if not unknown and not tiny:
                result["status"] = "legacy_unverified"
                return result
            kind = "tiny" if tiny else "mixed" if mixed else "boundary"
            for rect, lines, ids in safe_views(size, pos, unknown, range(len(pos)), 3, tiny):
                result["views"].append(dict(kind=kind,
                                            rect=rect, lines=lines, ids=ids))
            covered = {i for view in result["views"] for i in view["ids"]}
            # Close neighbours are not valid detector negatives. An unoccluded,
            # fully annotated interior can still train the separate crop classifier.
            result["face_only"] = [i for i, (_, x, y, r, b) in enumerate(pos)
                if i not in covered and min(r-x, b-y) >= 8
                and not any(intersects((x, y, r, b), pad(u, 2)) for u in unknown)]
            if not result["views"]:
                result["status"] = "no_safe_context"
            return result

        if unknown or len(tile_labels(pos, (0, 0, *size)) or []) != len(pos):
            raise ValueError("unsafe whole-frame sample")
        # Native contrast measurement inside visible panels. No validation feedback.
        im.draft("L", im.size)
        gray = np.asarray(im.convert("L"))
        result["light"] = int(gray[::16, ::16].mean())
        anchors = []
        for idx, (_, x, y, r, b) in enumerate(pos):
            patch = gray[int(y):math.ceil(b), int(x):math.ceil(r)]
            if not patch.size:
                continue
            short = min(r-x, b-y)*1536/max(size)
            q10, q90 = np.percentile(patch[::2, ::2], (10, 90))
            delta = float(q90-q10)
            if short < 28 or delta <= 65 or q90 <= 105 or result["light"] < 60:
                anchors.append((idx, round(short, 3), round(delta, 2), int(q90)))
        result["anchors"] = anchors
        return result


def jobs(v3, prev, native):
    quarantine = json.loads(checked(v3, "overseas_quarantine.json", QUARANTINE))
    source = json.loads(checked(v3, "sources.json", PINS["sources.json"]))["selected"]
    raw = checked(v3, "copies.jsonl", PINS["copies.jsonl"])
    external = {r["sha"] for rs in json.loads(checked(v3, "holdout-all/test.json",
                PINS["holdout-all/test.json"])).values() for r in rs}
    owner = {}
    times = defaultdict(list)
    for k, r in source.items():
        p = Path(r["path"])
        if owner.setdefault(p.parent, r["split"]) != r["split"] or k in external:
            raise ValueError("old split is not disjoint")
        if r["split"] != "train":
            times[r["country"]].append(float(p.stem))
    for path in sorted((native/"pool-1").glob("*/sources.jsonl")):
        for r in map(json.loads, path.read_bytes().splitlines()):
            times[r["country"]].append(float(r["time"]))
            external.update((r["sha"], r["source_sha"]))
    for vals in times.values():
        vals.sort()
    seen = set()
    for rel, h, key in map(json.loads, raw.splitlines()):
        p = Path(rel).with_suffix(".jpg")
        if key in seen or key in external or p.is_absolute() or ".." in p.parts:
            raise ValueError("unverified or duplicate source")
        seen.add(key)
        cc = p.parts[1] if len(p.parts)>2 else "ID"
        if cc not in COUNTRIES:
            raise ValueError("country not registered")
        original = source.get(key)
        if original and (original["country"] != cc or original["path"] != str(p)):
            raise ValueError("source attribution changed")
        role = owner.get(p.parent, "unknown_group")
        old = sorted(prev.get(key, set()))
        if not old and role == "train" and nearest(times[cc], float(p.stem)) < 120:
            role = "holdout_buffer"
        yield key, cc, p, h, old, role, quarantine.get(str(p))


def rank(anchors):
    """Keep small objects and low-contrast objects as separate priorities."""
    a = sorted(anchors, key=lambda r: (r[1], r[2]))
    b = sorted(anchors, key=lambda r: (r[2], r[1]))
    return list(dict.fromkeys(v[0] for pair in zip(a, b) for v in pair))


def extra_samples(rows, per_bucket):
    by = defaultdict(list)
    for row in rows:
        anchors = row["anchors"]
        if not anchors or row["status"] != "train":
            continue
        bucket = ("dim" if row["light"] < 60 or any(a[3] <= 105 for a in anchors)
                  else "flat" if any(a[2] <= 65 for a in anchors) else "small")
        if bucket == "small" and "tile" in row["prior"]:
            continue
        by[row["country"], bucket].append(row)
    for (_, bucket), group in sorted(by.items()):
        group.sort(key=lambda row: (min(a[1 if bucket == "small" else 2] for a in row["anchors"]),
                                    row["sha"]))
        # Select across severity, including hard cases, without taking a contiguous burst.
        if len(group) > per_bucket:
            group = [group[i*len(group)//per_bucket] for i in range(per_bucket)]
        for row in group:
            yield row, bucket


def make_views(raw, job):
    row, kind = job
    jpg = checked(raw, row["path"], row["sha"])
    xml = checked(raw, Path(row["path"]).with_suffix(".xml"), row["xml_sha"])
    pos, unknown = parse(xml, row["size"])
    if kind:
        views = [dict(rect=rect, lines=lines, ids=ids, kind=kind) for rect, lines, ids in
                 safe_views(row["size"], pos, unknown, rank(row["anchors"]), 1, True)]
    else:
        views = row["views"]
    out = []
    with Image.open(io.BytesIO(jpg)) as im:
        for view in views:
            rect = view["rect"]
            if (tile_labels(pos, rect) != view["lines"]
                    or any(intersects(rect, pad(box, MARGIN)) for box in unknown)):
                raise ValueError("tampered view")
            buf = io.BytesIO()
            im.crop(rect).convert("RGB").save(buf, format="JPEG", quality=97, subsampling=0)
            out.append((view, buf.getvalue()))
    return out


def inventory(v3, previous, native, dest, workers):
    info = check_manifest(previous)
    rows = list(map(json.loads, checked(previous, "manifest.jsonl", info["manifest_sha"]).splitlines()))
    prior = defaultdict(set)
    for row in rows:
        prior[row["sha"]].add(row["kind"])
    tasks = list(jobs(v3, prior, native))
    if len(tasks) != 58640:
        raise ValueError("partial archive")
    raw = local_root(v3/"raw")
    states = Counter()
    with (dest/"ledger.jsonl").open("xb") as log, ThreadPoolExecutor(workers) as pool:
        for n, (_, result) in enumerate(bounded(pool, lambda t: inspect(raw, t), tasks, workers), 1):
            log.write(encode(result))
            states[result["status"]] += 1
            if n % 1000 == 0:
                log.flush()
                print("verified", n, states, flush=True)
    return digest(dest/"ledger.jsonl")


def materialize(v3, previous, dest, workers, ledger):
    raw = local_root(v3/"raw")
    info = check_manifest(previous)
    old = list(map(json.loads, checked(previous, "manifest.jsonl", info["manifest_sha"]).splitlines()))
    rows = list(map(json.loads, checked(dest, "ledger.jsonl", ledger).splitlines()))
    parents = {r["sha"]:r for r in rows}
    images = {row["image_sha"] for row in old}
    images.update(parents)
    kinds = Counter()
    view_keys = set()
    accepted = defaultdict(set)
    train = dest/"images"/"train"
    labels = dest/"labels"/"train"
    train.mkdir(parents=True)
    labels.mkdir(parents=True)
    if shutil.disk_usage(dest).free < 180*(1 << 30):
        raise RuntimeError("storage reserve")
    jobs = [(row, None) for row in rows if row["views"]]
    jobs.extend(extra_samples(rows, 310))
    with (dest/"positive.jsonl").open("xb") as out, ThreadPoolExecutor(workers) as pool:
        for n, (job, views) in enumerate(bounded(pool, lambda t: make_views(raw, t), jobs, workers), 1):
            source = job[0]
            for view, data in views:
                image = sha(data)
                if image in images:
                    kinds["duplicate"] += 1
                    continue
                images.add(image)
                key = source["sha"]
                view_keys.add(key)
                label = ("\n".join(view["lines"])+"\n").encode()
                name = view["kind"]+"_"+image
                row = dict(country=source["country"], name=name, split="train", sha=key,
                           image_sha=image, label_sha=sha(label), kind=view["kind"], rect=view["rect"],
                           ids=view["ids"], path=source["path"], xml_sha=source["xml_sha"], boxes=len(view["ids"]))
                (train/(name+".jpg")).write_bytes(data)
                (labels/(name+".txt")).write_bytes(label)
                accepted[key].update(view["ids"])
                kinds[row["kind"]] += 1
                out.write(encode(row))
            if n % 1000 == 0:
                print("views", n, kinds, flush=True)
    counts = defaultdict(Counter)
    for row in rows:
        c = counts[row["country"]]
        c["originals"] += 1
        if row["status"] == "val":
            c["val" if row["prior"] else "reserved"] += 1
            continue
        if row["prior"]:
            c["continued"] += 1
        elif row["sha"] in view_keys:
            c["recovered"] += 1
            c["recovered_boxes"] += len(accepted[row["sha"]])
        else:
            c["unused"] += 1
        if row.get("mixed") and row["sha"] in view_keys:
            c["mixed_frames"] += 1
            c["mixed_boxes"] += len(accepted[row["sha"]])
    for c in counts.values():
        if sum(c[k] for k in ("continued", "recovered", "val", "unused", "reserved")) != c["originals"]:
            raise RuntimeError("accounting error")
    state = dict(version=VERSION, base=DATA, ledger=ledger, kinds=kinds, countries=counts,
                 script=digest(Path(__file__)), manifest=digest(dest/"positive.jsonl"), validation_only=True)
    (dest/"complete.json").write_bytes(encode(state))
    print(state, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("v3", "previous", "native", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--workers", default=2, type=int, choices=(1, 2, 3, 4))
    a = p.parse_args()
    v3, prev, native = map(local_root, (a.v3, a.previous, a.native))
    dest = new_dir(a.output)
    ledger = inventory(v3, prev, native, dest, a.workers)
    materialize(v3, prev, dest, a.workers, ledger)
