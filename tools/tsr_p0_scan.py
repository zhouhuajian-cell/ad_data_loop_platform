"""Read-only frame_screen reconciliation. Persist only to a separate run root."""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import cv2
import numpy as np

MODEL = "rc10m-front-v1-4178ea42ca6b-acb72cb22996"
TASK = "890de4a3a0d44535826c9caf53492da4"
CONFIG = Path("/data/avsynth/state/frame_screen") / TASK
SOURCES = Path("/opt/ue5_releases/tsr-countries-20261228/ro/sources.json")
CACHE = Path("/data/avsynth/state/rc10m-loop")
PLATFORM = Path("/opt/ue5_synth/tools")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def atomic(path, obj):
    path = Path(path)
    tmp = path.with_name(".%s.%d.tmp" % (path.name, os.getpid()))
    with tmp.open("w", encoding="utf8") as stream:
        json.dump(obj, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def shapes(row, im, std_shape, minimum):
    passed = False
    for h in row["hits"]:
        x, y, r, b = box = h["box"]
        h["shape"] = std_shape(im, box)
        h["usable"] = min(r-x, b-y) >= minimum and h["shape"] in ("circle","square","triangle")
        passed |= h["usable"]
    if passed:
        return "candidate"
    sizes = [(z[2]-z[0],z[3]-z[1]) for z in (h["box"] for h in row["hits"])]
    eligible = [(w,h) for w,h in sizes if min(w,h)>=minimum]
    if not eligible:
        return "small"
    return "shape" if any(.85<=w/h<=1.18 for w,h in eligible) else "aspect"


def scan(out, source_file, task, cache, workers=4):
    sys.path.insert(0,str(PLATFORM))
    from batch_replace import std_shape
    from rc10m_countries import rules, choose
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    status = read(task/"status.json")
    cfg = status["config"]
    country = cfg["country"]
    policy = cfg["policy"]
    cut = cfg["confidence"]
    config = rules()
    if (policy != MODEL or cfg["detector"] != policy or country not in config["existing"]
            or status["state"] not in ("review","done") or status["id"] != task.name
            or read(task/"excluded.json")):
        raise ValueError("Untrusted source model, unresolved exclusions or country review required")
    paths = read(source_file)
    base = Path(cfg["directory"]).resolve(strict=True)
    rows = read(task/"rows.json")
    lookup = {r["path"]:r for r in rows}
    if (not paths or len(paths)!=len(set(paths)) or len(paths)!=status["scanned"]
            or len(lookup)!=len(rows) or len(rows)!=status["matched"] or set(lookup)-set(paths)):
        raise ValueError("Snapshot size or identity drift")
    files = [source_file,task/"config.json",task/"status.json",task/"rows.json",task/"excluded.json",
             PLATFORM/"batch_replace.py",Path(__file__)]
    hashes = {str(p):digest(p.read_bytes()) for p in files}
    sig = digest(json.dumps(hashes,sort_keys=True).encode())
    out.mkdir(parents=True,exist_ok=True)
    if (out/"snapshot.json").exists() and read(out/"snapshot.json")["id"]!=sig:
        raise ValueError("Run already bound to different inputs")
    atomic(out/"snapshot.json",dict(id=sig,files=hashes,source_job=task.name,country=country,model=policy,cut=cut))
    for parent in {Path(p).parent for p in paths}:
        if base not in parent.resolve(strict=True).parents or choose(country,parent,config)!=country:
            raise ValueError("Out of scope source")
    def item(arg):
        idx,path = arg
        p = Path(path)
        excluded = "无用数据" in p.parts
        summary = dict(index=idx,path=path,excluded=excluded,job=task.name)
        if excluded:
            return dict(summary,state="excluded",matched=path in lookup)
        try:
            if p.is_symlink() or p.suffix.lower() not in (".jpg",".jpeg",".png"):
                raise ValueError("source format")
            raw = p.read_bytes()
            sha = digest(raw)
            summary["sha256"] = sha
            summary["bytes"] = len(raw)
            dets = read(cache/policy/(sha+".json"))
            im = cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR|cv2.IMREAD_IGNORE_ORIENTATION)
            if im is None:
                raise ValueError("image decode")
            height,width = im.shape[:2]
            summary.update(width=width,height=height)
            expected = [(d["bbox"],d["conf"]) for d in dets if d["conf"]>=cut]
            row = lookup.get(path)
            if (row is None) != (not expected):
                raise ValueError("frame/cache mismatch")
            if row is None:
                return dict(summary,state="negative")
            if (row["sha256"]!=sha or (row["height"],row["width"])!=(height,width)
                    or any(h["source"]!=policy for h in row["hits"])
                    or sorted((h["box"],h["score"]) for h in row["hits"])!=sorted(expected)):
                raise ValueError("box/cache mismatch")
            reason = shapes(row,im,std_shape,24)
            return dict(summary,state=reason,hits=row["hits"])
        except Exception as exc:
            return dict(summary,state="invalid",error=type(exc).__name__+":"+str(exc)[:110])
    t = time.monotonic()
    counts = Counter()
    batch = 250
    seen = set()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for offset in range(0,len(paths),batch):
            dest = out/("part-%05d.json"%offset)
            if dest.exists():
                chunk = read(dest)
                if [r["path"] for r in chunk]!=paths[offset:offset+batch]:
                    raise ValueError("scan chunk mismatch")
            else:
                chunk = list(pool.map(item,enumerate(paths[offset:offset+batch],offset)))
            for r in chunk:
                counts[r["state"]] += 1
                if "hits" in r:
                    counts["boxes"] += len(r["hits"])
                    counts["usable_boxes"] += sum(h["usable"] for h in r["hits"])
                if r["state"]=="excluded" and r["matched"]:
                    counts["excluded_matched"]+=1
                if "sha256" in r:
                    if r["sha256"] in seen:
                        counts["duplicate_content"] += 1
                    seen.add(r["sha256"])
            if not dest.exists() and not any(r["state"]=="invalid" for r in chunk):
                atomic(dest,chunk)
            done=offset+len(chunk)
            stat=dict(snapshot=sig,total=len(paths),done=done,counts=counts,elapsed=round(time.monotonic()-t,1))
            atomic(out/"progress.json",stat)
            if counts["invalid"]:
                raise ValueError(str([r["error"] for r in chunk if "error" in r][:3]))
            if done%2000==0 or done==len(paths):
                print(json.dumps(stat),flush=True)
    if any(digest(p.read_bytes())!=hashes[str(p)] for p in files):
        raise ValueError("source snapshot changed")
    atomic(out/"complete.json",dict(stat,parts={p.name:digest(p.read_bytes()) for p in sorted(out.glob("part-*.json"))}))


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("output",type=Path)
    ap.add_argument("--sources",type=Path,default=SOURCES)
    ap.add_argument("--task",type=Path,default=CONFIG)
    ap.add_argument("--cache",type=Path,default=CACHE)
    ap.add_argument("--workers",type=int,default=4)
    args=ap.parse_args()
    scan(args.output,args.sources,args.task,args.cache,args.workers)
