"""Build a private full-frame dataset with optional native-resolution 3x2 crops.

python -B tools/tsr_rc4_full.py V3_DIR NEW_OUTPUT_DIR --pilot-per-country 8 --tile-limit 32
Omit --pilot-per-country for the complete V3 split. Only prepare.json marks completion.
No source images are linked and no unverified negative images are admitted.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
from PIL import Image, __version__ as PIL_VERSION
if __package__:
    from . import tsr_rc4_tiles as tiles
    from .tsr_rc3_local import local_root
else:
    import tsr_rc4_tiles as tiles
    from tsr_rc3_local import local_root


MAX_TILES = 16384
MAX_GIB = 150
INPUT_COUNTS = {"train": 49085, "val": 8701}


def encode(row):
    return (json.dumps(row, sort_keys=True, allow_nan=False) + "\n").encode()


def code_pins():
    # Bind the exact modules being used, even in a separate versioned tools tree.
    filenames = ("tsr_rc4_full", "tsr_rc4_tiles", "tsr_geometry", "train_tsr_sign_global_multi",
                 "tsr_mining", "tsr_country", "tsr_rc3_local")
    base = (__package__ + ".") if __package__ else ""
    paths = [Path(__file__)] + [Path(sys.modules[base+n].__file__) for n in filenames[1:]]
    return {p.name: tiles.sha(p.read_bytes()) for p in paths}


def sources(root, pilot):
    """Validate all paired identities, including val, before opening the output."""
    train, held = tiles.inventory(root)
    def pinned(name):
        return tiles.checked(root, name, tiles.PINS[name])
    selection = json.loads(pinned("sources.json"))["selected"]
    if Counter(s["split"] for s in selection.values()) != INPUT_COUNTS:
        raise ValueError("unexpected V3 split counts")
    external = {r["sha"] for rows in json.loads(pinned("holdout-all/test.json")).values() for r in rows}
    if external.intersection(selection):
        raise ValueError("external test overlap")
    copies = {path: (xsha, key) for path,xsha,key in map(json.loads,pinned("copies.jsonl").splitlines())}
    parts = defaultdict(list)
    for cc,entries in train.items():
        parts["train",cc].extend(entries)
    for key,row in selection.items():
        if row["split"] == "val":
            path = Path(row["path"])
            xsha, image_key = copies[path.with_suffix(".xml").as_posix()]
            if key != image_key or row["country"] not in tiles.COUNTRIES:
                raise ValueError("unrecognized validation source")
            parts["val",row["country"]].append((key,path,xsha))
    jobs = []
    for (split,cc),entries in sorted(parts.items()):
        entries.sort(key=lambda item: tiles.sha(("rc4-full-"+item[0]).encode()))
        jobs.extend(dict(split=split,country=cc,sha=k,path=str(p),xml_sha=x)
                    for k,p,x in entries[:pilot or None])
    return jobs, held.union(selection)


def parse(xml, size):
    """Non-POS boxes are exclusion zones, never implicit background."""
    root = ET.fromstring(xml)
    signs = root.findall(".//TrafficSign")
    if len(signs) != 1 or any(int(n.get("Amount",0)) or len(n) for n in root.findall(".//MissedLabel")):
        raise ValueError("missing_or_incomplete_annotation")
    items = signs[0].findall("Object")
    if not items or len(items) != int(signs[0].get("Amount",len(items))):
        raise ValueError("empty_or_inconsistent_annotation")
    boxes, uncertain = [], []
    for obj in items:
        a = obj.attrib
        x,y,r,b = tiles.bounds(a)
        if (a.get("labelType","").upper() != "POS" or a.get("isVirtualScene","false").lower() != "false"
                or not (0 <= x < r <= size[0] and 0 <= y < b <= size[1])):
            uncertain.append((x,y,r,b))
            continue
        boxes.append((tiles.map_coarse(a), x,y,r,b))
    if not boxes:
        raise ValueError("no_verified_positive")
    return boxes, uncertain


def views(w,h):
    """Same grid as tests/tsr_rc3_resolution.py. No interpolation or enlargement."""
    for j in range(2):
        for i in range(3):
            yield (max(0,round(w*(i-.1)/3)),max(0,round(h*(j-.1)/2)),
                   min(w,round(w*(i+1.1)/3)),min(h,round(h*(j+1.1)/2)))


def choose(boxes, uncertain, size):
    """One candidate per image. Favor centered, fully visible small target views."""
    best = None
    for rect in views(*size):
        l,t,u,v = rect
        if any(x < u and y < v and r > l and b > t for x,y,r,b in uncertain):
            continue
        lines = tiles.tile_labels(boxes,rect)
        if not lines:
            continue
        for idx,box in enumerate(boxes):
            _,x,y,r,b = box
            short = tiles.project(box,size)
            if short >= 32 or not (l <= x < r <= u and t <= y < b <= v):
                continue
            bucket = tiles.BINS[0 if short < 8 else 1 if short < 16 else 2]
            projected = tiles.project(box,(u-l,v-t))
            rank = (projected < 4, short, -min(x-l, y-t, u-r, v-b))
            if best is None or rank < best[0]:
                best = (rank, dict(rect=rect,anchor=idx,bucket=bucket,projected=short,
                                   tile_projected=projected,lines=lines))
    return best[1] if best else None


def inspect(raw, row):
    path = Path(row["path"])
    try:
        xml = tiles.checked(raw,path.with_suffix(".xml"),row["xml_sha"])
        jpg = tiles.checked(raw,path,row["sha"])
        with Image.open(io.BytesIO(jpg)) as im:
            size = im.size
            if im.format != "JPEG" or im.getexif().get(274,1) != 1 or not jpg.endswith(b"\xff\xd9"):
                raise ValueError("unsafe_jpeg")
            im.load()
        boxes, unknown = parse(xml,size)
        sample = choose(boxes,unknown,size) if row["split"]=="train" else None
        if unknown:
            return "uncertain_or_outside", None, None, sample
        lines = tiles.tile_labels(boxes,(0,0,*size))
        if not lines or len(lines)!=len(boxes):
            raise ValueError("incomplete_full_frame")
        meta = dict(size=size, tiny=sum(min(r-x,b-y)<8 for _,x,y,r,b in boxes), lines=lines)
        return None, jpg, meta, sample
    except (OSError, ET.ParseError, KeyError, ValueError, Image.DecompressionBombError) as exc:
        # Input exceptions are quarantined. Never catch writer failures here.
        return f"{type(exc).__name__}: {str(exc)[:160]}", None, None, None


def crop(raw, item):
    row, sample = item
    with Image.open(io.BytesIO(tiles.checked(raw,row["path"],row["sha"]))) as im:
        buf = io.BytesIO()
        im.crop(sample["rect"]).convert("RGB").save(buf,format="JPEG",quality=97,subsampling=0)
        return buf.getvalue()


def bounded(pool, fn, items, workers):
    # Keep at most two work queues of decoded image results in memory.
    from collections import deque
    todo = deque()
    for item in items:
        todo.append((item,pool.submit(fn,item)))
        if len(todo)>=workers*2:
            job,result=todo.popleft()
            yield job,result.result()
    for job,result in todo:
        yield job,result.result()


def build(v3_dir, output, tile_limit=MAX_TILES, workers=6, max_gib=MAX_GIB, pilot_per_country=0):
    if not (0<=tile_limit<=MAX_TILES and 1<=workers<=12 and 0<max_gib<=MAX_GIB and pilot_per_country>=0):
        raise ValueError("invalid tile, worker, disk or pilot limits")
    root = local_root(v3_dir)
    raw = local_root(root/"raw")
    raw.relative_to(root)
    output = Path(output)
    parent = local_root(output.parent)
    if output.name in ("",".","..") or parent == root or root in parent.parents:
        raise ValueError("choose a new output outside V3")
    jobs, reserved = sources(root,pilot_per_country)
    code = code_pins()
    dest = parent/output.name
    dest.mkdir()
    dest = local_root(dest)
    for kind in ("images","labels"):
        for split in ("train","val"):
            folder = dest/kind/split
            folder.mkdir(parents=True)
            local_root(folder)

    budget = max_gib*(1<<30)
    used = 0
    def fits(n):
        return used+n+(1<<20)<=budget
    def write(file,data):
        nonlocal used
        if not fits(len(data)):
            raise RuntimeError("source and provenance exceed the disk budget")
        file.write(data)
        used+=len(data)

    counts = Counter(full_train=0,full_val=0,tiles=0,train=0,val=0,negatives=0)
    distribution=Counter()
    reasons=Counter()
    groups=defaultdict(list)
    rejected=dest/"excluded.jsonl"
    samples=dest/"manifest.jsonl"
    def emit(row, jpg, meta, kind):
        name=kind+"_"+row["sha"]
        part=row["split"]
        lines=meta["lines"]
        labels=("\n".join(lines)+"\n").encode()
        extra={k:v for k,v in meta.items() if k!="lines"}
        record=dict(row,name=name,kind=kind,image_sha=tiles.sha(jpg),label_sha=tiles.sha(labels),
                    boxes=len(lines),**extra)
        entry=encode(record)
        if not fits(len(jpg)+len(labels)+len(entry)):
            if kind=="tile":
                return False
            raise RuntimeError("full frames exceed disk budget")
        if (counts["train"]+counts["val"])%128==0 and shutil.disk_usage(dest).free < (2<<30):
            raise RuntimeError("insufficient local disk reserve")
        with (dest/"images"/part/(name+".jpg")).open("xb") as image:
            write(image,jpg)
        with (dest/"labels"/part/(name+".txt")).open("xb") as label:
            write(label,labels)
        write(log,entry)
        counts[part]+=1
        counts["boxes_"+part]+=len(lines)
        counts["tiles" if kind=="tile" else "full_"+part]+=1
        counts["tiny_"+part]+=meta.get("tiny",0)
        distribution[":".join([part,row["country"],meta.get("bucket","full")])]+=1
        return True

    with ThreadPoolExecutor(workers) as pool, samples.open("xb") as log, rejected.open("xb") as excluded:
        for i,(row,result) in enumerate(bounded(pool,lambda row:inspect(raw,row),jobs,workers),1):
            error,jpg,meta,sample=result
            if sample is not None and tile_limit:
                groups[row["country"],sample["bucket"]].append((row,sample))
            if error:
                reasons[error.split(":")[0]]+=1
                counts["excluded_full"]+=1
                write(excluded,encode(dict(row,reason=error)))
            else:
                emit(row,jpg,meta,"full")
            if i%1000==0:
                print("full",i,len(jobs),used,flush=True)
        if counts["full_train"]+counts["full_val"]+counts["excluded_full"]!=len(jobs):
            raise ValueError("source accounting mismatch")
        if not counts["full_train"] or not counts["full_val"]:
            raise ValueError("empty full-frame train or validation split")
        for cc in {j["country"] for j in jobs if j["split"]=="train"}:
            if not distribution["train:"+cc+":full"]:
                raise ValueError("no valid training frames for "+cc)
        for (row,sample),jpg in bounded(pool,lambda item:crop(raw,item),tiles.balanced(groups),workers):
            if counts["tiles"]>=tile_limit:
                break
            key=tiles.sha(jpg)
            if key in reserved:
                counts["duplicate_tile"]+=1
                write(excluded,encode(dict(row,reason="duplicate_tile",tile_sha=key)))
                continue
            if not emit(row,jpg,sample,"tile"):
                counts["tile_budget_stop"]+=1
                break
            reserved.add(key)
            if counts["tiles"]%1000==0:
                print("tiles",counts["tiles"],tile_limit,used,flush=True)

    spec=encode(dict(path=str(dest),train="images/train",val="images/val",names=list(tiles.CLASSES)))
    with (dest/"dataset.yaml").open("xb") as f:
        write(f,spec)
    if code!=code_pins():
        raise ValueError("preparation code changed")
    info=dict(version="rc4-full-1",names=list(tiles.CLASSES),pins=tiles.PINS,code=code,
              source=str(root),pilot_per_country=pilot_per_country,selected=len(jobs),
              tile_limit=tile_limit,max_gib=max_gib,counts=counts,distribution=distribution,
              excluded_reasons=reasons,bytes_before_prepare=used,pillow=PIL_VERSION,
              manifest_sha=tiles.sha(samples.read_bytes()),excluded_sha=tiles.sha(rejected.read_bytes()),
              yaml_sha=tiles.sha(spec))
    with (dest/"prepare.json").open("xb") as f:
        write(f,encode(info))
    return info


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("v3_dir",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--tile-limit",type=int,default=MAX_TILES)
    p.add_argument("--workers",type=int,default=6)
    p.add_argument("--max-gib",type=int,default=MAX_GIB)
    p.add_argument("--pilot-per-country",type=int,default=0)
    print(json.dumps(build(**vars(p.parse_args())),indent=2))
