"""Prepare a bounded training-only set of small-sign views from the local V3 archive.

python -B tools/tsr_rc4_tiles.py V3_DIR NEW_OUTPUT_DIR --limit 64 --scan-per-country 80 --max-mib 128

The default is a pilot. --scan-per-country 0 indexes all available training
sources. Only a completed run has summary.json. Keep the V3 full-frame replay
and independent validation sets separate from these positive tiles.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import random
import shutil
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
from PIL import Image
if __package__:
    from .tsr_rc3_local import local_root
    from .tsr_geometry import bounds
    from .train_tsr_sign_global_multi import map_coarse
    from .tsr_mining import CLASSES
else:
    from tsr_rc3_local import local_root
    from tsr_geometry import bounds
    from train_tsr_sign_global_multi import map_coarse
    from tsr_mining import CLASSES


PINS = {
    "sources.json": "90a059734f249f66c9e22871d2953cb4be5e90a0614d6621301129e1d960a18b",
    "copies.jsonl": "f671cf655b08cf3ec04a7113917a6bb42550a282f8886fb05764c592fb3fadd3",
    "holdout-all/test.json": "6ef6139a9cba668cfdd8ab963a23110f2a2a58ca1435c7116c3e9c9c8a558fe5",
}
COUNTRIES = ("AT", "BR", "CZ", "DE", "ID", "RU", "SK", "TH")
BINS = ("<8", "8-16", "16-32")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(root, relative, expected):
    path = (root / relative).resolve(strict=True)
    path.relative_to(root)
    if path.stat().st_dev != root.stat().st_dev:
        raise ValueError("input outside local archive")
    raw = path.read_bytes()
    if sha(raw) != expected:
        raise ValueError("archive hash mismatch: " + str(relative))
    return raw


def inventory(root):
    def pinned(name):
        return checked(root, name, PINS[name])
    source = json.loads(pinned("sources.json"))["selected"]
    holdout = json.loads(pinned("holdout-all/test.json"))
    held = {r["sha"] for items in holdout.values() for r in items}
    held.update(k for k,v in source.items() if v["split"] != "train")
    val_groups = {Path(v["path"]).parent for v in source.values() if v["split"] != "train"}
    copied = {}
    for line in pinned("copies.jsonl").splitlines():
        rel, xml_key, key = json.loads(line)
        path = Path(rel)
        if path.is_absolute() or ".." in path.parts or rel in copied:
            raise ValueError("invalid or duplicate archive record")
        copied[rel] = (xml_key,key)
    by_country = defaultdict(list)
    for key, item in source.items():
        if item["split"] != "train":
            continue
        country = item["country"]
        path = Path(item["path"])
        if country not in COUNTRIES or key in held or path.parent in val_groups:
            raise ValueError("train/validation overlap or unsupported country")
        xml_key,image_key = copied[path.with_suffix(".xml").as_posix()]
        if key != image_key:
            raise ValueError("image identity mismatch")
        by_country[country].append((key,path,xml_key))
    return by_country,held


def objects(xml, width, height):
    """Recover small XML boxes removed from the old YOLO text files."""
    root = ET.fromstring(xml)
    sign = root.find(".//TrafficSign")
    if sign is None or any(int(node.get("Amount",0)) or len(node)
                           for node in root.findall(".//MissedLabel")):
        return []
    items = sign.findall("Object")
    if len(items) != int(sign.get("Amount",len(items))):
        return []
    out = []
    for obj in items:
        a = obj.attrib
        if a.get("labelType","").upper() != "POS" or a.get("isVirtualScene","false").lower() != "false":
            return []
        x,y,r,b = bounds(a)
        if not (0 <= x < r <= width and 0 <= y < b <= height):
            return []
        out.append((map_coarse(a),x,y,r,b))
    return out


def project(box, size):
    _,x,y,r,b = box
    return min(r-x,b-y)*960/max(size)


def tile_labels(boxes, tile):
    """Reject an entire tile if any labeled POS panel straddles its border."""
    l,t,u,v = tile
    width,height = u-l,v-t
    lines = []
    for cls,x,y,r,b in boxes:
        if x >= u or y >= v or r <= l or b <= t:
            continue
        if x < l or y < t or r > u or b > v:
            return None
        lines.append(f"{cls} {(x+r-2*l)/(2*width):.8f} {(y+b-2*t)/(2*height):.8f} "
                     f"{(r-x)/width:.8f} {(b-y)/height:.8f}")
    return lines or None


def choose_tile(boxes, size, rng):
    """One crop per source, prioritizing its smallest recoverable sign."""
    width,height = size
    for i in sorted(range(len(boxes)), key=lambda k: project(boxes[k],size)):
        anchor = boxes[i]
        projected = project(anchor,size)
        if projected >= 32:
            break
        _,x,y,r,b = anchor
        short = min(r-x,b-y)
        # Aim for ~24 px at training input while retaining spatial context.
        side = min(width,height,960,max(320,round(short*40)))
        if short*960/side < 8 or side >= max(size):
            continue
        for _ in range(16):
            l = max(0,min(width-side,round((x+r)/2-side*rng.uniform(.15,.85))))
            t = max(0,min(height-side,round((y+b)/2-side*rng.uniform(.15,.85))))
            rect = (l,t,l+side,t+side)
            labels = tile_labels(boxes,rect)
            if labels and l <= x and t <= y and r <= l+side and b <= t+side:
                bucket = BINS[0 if projected < 8 else 1 if projected < 16 else 2]
                return bucket, dict(rect=rect, anchor=i, projected=projected,
                                    tile_projected=short*960/side, labels=labels)
    return None


def balanced(groups):
    """Round-robin countries; cycle the remaining size bins within each."""
    positions = Counter()
    while any(groups.values()):
        for cc in COUNTRIES:
            for _ in BINS:
                bucket = BINS[positions[cc] % len(BINS)]
                positions[cc] += 1
                if groups.get((cc,bucket)):
                    yield groups[cc,bucket].pop()
                    break


def build(v3_dir, output, limit=64, scan_per_country=80, max_mib=128):
    if limit <= 0 or max_mib <= 0 or scan_per_country < 0:
        raise ValueError("invalid preparation limits")
    v3 = local_root(v3_dir)
    requested = Path(output)
    parent = local_root(requested.parent)
    if requested.name in ("",".","..") or parent == v3 or v3 in parent.parents:
        raise ValueError("use a new directory outside the V3 archive")
    dest = parent/requested.name
    if dest.exists() or dest.is_symlink():
        raise FileExistsError(dest)
    raw = local_root(v3/"raw")
    raw.relative_to(v3)
    sources,held = inventory(v3)
    groups = defaultdict(list)
    skipped = Counter()
    indexed = Counter()
    for cc in COUNTRIES:
        items = sorted(sources[cc],key=lambda r:sha(("rc4-"+r[0]).encode()))
        for key,path,xml_key in items[:scan_per_country or None]:
            indexed[cc] += 1
            xml = checked(raw,path.with_suffix(".xml"),xml_key)
            with Image.open(io.BytesIO(checked(raw,path,key))) as im:
                size = im.size
            boxes = objects(xml,*size)
            candidate = choose_tile(boxes,size,random.Random(key)) if boxes else None
            if not candidate:
                skipped["no_valid_tile" if boxes else "unverified"] += 1
                continue
            bucket,meta = candidate
            groups[cc,bucket].append(dict(meta, sha=key, xml_sha=xml_key, path=str(path),
                                           country=cc, bucket=bucket, size=size, split="train",
                                           original_small=sum(min(r-x,b-y)<8 for _,x,y,r,b in boxes)))
    if not groups:
        raise ValueError("no eligible training tiles")
    dest.mkdir()
    dest = local_root(dest)
    images,labels = dest/"images/train", dest/"labels/train"
    for folder in (images,labels):
        folder.mkdir(parents=True)
        local_root(folder)
    used=written=box_count=0
    delivered=Counter()
    budget=max_mib*(1<<20)
    seen=set()
    manifest = dest/"tiles.jsonl"
    with manifest.open("xb") as stream:
        for row in balanced(groups):
            if written >= limit:
                break
            if shutil.disk_usage(dest).free < 512*(1<<20):
                raise RuntimeError("local storage reserve reached")
            key=row["sha"]
            with Image.open(io.BytesIO(checked(raw,row["path"],key))) as im:
                buf=io.BytesIO()
                im.crop(row["rect"]).convert("RGB").save(buf,format="JPEG",quality=97,subsampling=0)
                encoded=buf.getvalue()
            tile_sha=sha(encoded)
            if tile_sha in held or tile_sha in seen:
                skipped["duplicate_or_held"]+=1
                continue
            lines=row.pop("labels")
            txt=("\n".join(lines)+"\n").encode()
            row.update(tile_sha=tile_sha, label_sha=sha(txt), boxes=len(lines))
            entry=(json.dumps(row,sort_keys=True,allow_nan=False)+"\n").encode()
            cost=len(encoded)+len(txt)+len(entry)
            if used+cost+32768 > budget:
                skipped["size_limit"]+=1
                break
            with (images/(key+".jpg")).open("xb") as f:
                f.write(encoded)
            with (labels/(key+".txt")).open("xb") as f:
                f.write(txt)
            stream.write(entry)
            seen.add(tile_sha)
            written+=1
            used+=cost
            box_count+=len(lines)
            delivered[row["country"]+":"+row["bucket"]]+=1
    if not written:
        raise ValueError("no tiles written")
    result=dict(version="rc4-tiles-1", pins=PINS, split="train", names=list(CLASSES),
                limit=limit, scan_per_country=scan_per_country, max_mib=max_mib, indexed=indexed,
                skipped=skipped, tiles=written, boxes=box_count, bytes_before_summary=used,
                distribution=delivered, manifest_sha=sha(manifest.read_bytes()))
    payload=json.dumps(result,indent=2,sort_keys=True).encode()
    if used+len(payload)>budget:
        raise RuntimeError("output budget exceeded")
    with (dest/"summary.json").open("xb") as f:
        f.write(payload)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v3_dir",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--limit",type=int,default=64)
    parser.add_argument("--scan-per-country",type=int,default=80)
    parser.add_argument("--max-mib",type=int,default=128)
    print(json.dumps(build(**vars(parser.parse_args())),indent=2))
