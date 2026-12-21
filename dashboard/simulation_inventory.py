"""Production simulation inventory from real annotation/output-image pairs.

All counters describe generated data. GND uses frames and rendered mask pixels;
TSR/OBJ use synthetic target instances in those frames.
"""
from collections import Counter, defaultdict
from pathlib import Path
import json
import os
import threading
import time

_LOCK = threading.Lock()
_CACHE = {}
_LAST = (0.0, None)


def read_json(path):
    try:
        with path.open(encoding="utf8") as f:
            value = json.load(f)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def number(value):
    try:
        return max(0, int(value or 0))
    except (ValueError, TypeError, OverflowError):
        return 0


def directories(tsr_root):
    seen = set()
    for root, default in ((Path(tsr_root), "TSR"), (Path("/data/render_hybrid"), ""), (Path("/data/render"), "")):
        if not root.is_dir():
            continue
        for d in root.iterdir():
            module = default or ("OBJ" if d.name.startswith(("objtask_", "obj3d_", "obj_")) else
                                 "GND" if d.name.startswith(("gndtask_", "manual_gnd_", "gnd_")) else "")
            if not module or not (d / "annotations").is_dir():
                continue
            real = d.resolve()
            if real in seen:
                continue
            seen.add(real)
            yield d, module


def tsr_category(name):
    low = name.lower()
    if "speed" in low:return "限速类"
    if "warning" in low or "warn" in low:return "警告类"
    if "prohibition" in low or "no_" in low or "forbid" in low:return "禁令类"
    if any(x in low for x in ("mandatory", "indication", "guide", "info")):return "指示类"
    return "其他标牌"


def image_names(d):
    names = set()
    for folder in (d, d/"frames"):
        if folder.is_dir():
            with os.scandir(folder) as entries:
                names.update(x.name for x in entries if x.name.lower().endswith((".jpg",".jpeg",".png")) and x.is_file())
    return names


def metadata(d):
    result = {}
    for name in ("summary.json","task.json","distribution_stats.json","config.json","trajectory_manifest.json","manifest.json"):
        value = read_json(d/name)
        for key,val in value.items():
            if key not in {"country","params","mat","dataset","source","created","frames","xml_status","auto_qc_rate","training_eligible","quota_gap","targets_planned","targets_actual","version","renderer","module","state","complete"}:
                continue
            if result.get(key) in (None,"",[],{}):
                result[key]=val
    return result


def obj_instances(row, module):
    for obj in row.get("objects") or []:
        if not isinstance(obj,dict):
            continue
        source=str(obj.get("source") or "")
        if module=="OBJ" and not source.startswith("synthetic"):
            continue
        if module=="TSR" and source and not source.startswith("synthetic"):
            continue
        if obj.get("in_front") is False or obj.get("visible_ratio")==0:
            continue
        box=obj.get("bbox2d_sim") or obj.get("bbox2d") or obj.get("bbox")
        if not isinstance(box,list) or len(box)!=4:
            continue
        try:
            if not (float(box[2])>float(box[0]) and float(box[3])>float(box[1])):
                continue
        except (ValueError,TypeError):
            continue
        yield str(obj.get("class") or obj.get("category") or "未分类")


def marking_class(row, meta):
    params={**(meta.get("params") or {}),**(row.get("params") or {})}
    items=params.get("gnd_items") or []
    names={str(x.get("asset")) for x in items if isinstance(x,dict) and x.get("asset")}
    if len(names)>1:return "多类型标线"
    if names:return next(iter(names))
    return str(params.get("mat") or params.get("lane_type") or meta.get("mat") or "未分类标线")


def scan(d,module):
    files=[]
    for p in (d/"annotations").glob("*.json"):
        try:
            s=p.stat()
            files.append((p,s.st_mtime_ns,s.st_size))
        except OSError:
            continue
    files.sort()
    if not files:return None
    images=image_names(d)
    meta_stamp=tuple((p.name,p.stat().st_mtime_ns) for p in (d/name for name in ("summary.json","task.json","distribution_stats.json","config.json","trajectory_manifest.json","manifest.json")) if p.is_file())
    fingerprint=(tuple((str(p.name),m,s) for p,m,s in files),frozenset(images),meta_stamp)
    cache_key=str(d.resolve())
    cached=_CACHE.get(cache_key)
    if cached and cached[0]==fingerprint:return cached[1]
    meta=metadata(d)
    country=str(meta.get("country") or (meta.get("params") or {}).get("country") or "未知").strip().upper() or "未知"
    classes=Counter()
    frames=targets=synthetic_frames=marking_pixels=0
    for p,_,_ in files:
        annotation=read_json(p)
        if not annotation:continue
        stem=str(annotation.get("frame") or p.stem)
        suffix={"TSR":"_composed.jpg","OBJ":"_obj.jpg","GND":"_gnd.jpg"}[module]
        name=str(annotation.get("image") or stem+suffix)
        if Path(name).name not in images:continue
        if annotation.get("rendered") is False or annotation.get("frame_status") in ("failed","error"):
            continue
        frames+=1
        if module=="GND":
            pixels=number(annotation.get("synthetic_pixels"))
            if pixels:
                synthetic_frames+=1
                marking_pixels+=pixels
                classes[marking_class(annotation,meta)]+=1
        else:
            names=list(obj_instances(annotation,module))
            if names:
                synthetic_frames+=1
                targets+=len(names)
                classes.update(names)
    if not frames:return None
    job=d.name[5:] if d.name.startswith("walk_") else d.name
    try:created=float(meta.get("created") or d.stat().st_mtime)
    except (ValueError,TypeError):created=d.stat().st_mtime
    value=dict(job=job,name=d.name,dir=str(d),module=module,country=country,frames=frames,
               targets=targets,synthetic_frames=synthetic_frames,marking_pixels=marking_pixels,
               classes=dict(classes),meta=meta,created=created)
    _CACHE[cache_key]=(fingerprint,value)
    return value


def inventory(tsr_root):
    global _LAST
    with _LOCK:
        now=time.monotonic()
        if _LAST[1] is not None and now-_LAST[0]<5:return _LAST[1]
        rows=[]
        live=set()
        for d,mod in directories(tsr_root):
            live.add(str(d.resolve()))
            try:
                item=scan(d,mod)
                if item:rows.append(item)
            except OSError:
                continue
        for key in list(_CACHE):
            if key not in live:_CACHE.pop(key)
        _LAST=(now,rows)
        return rows


def stats(tsr_root,country="",module=""):
    module=module if module in ("TSR","OBJ","GND") else ""
    rows=inventory(tsr_root)
    chosen=[r for r in rows if (not country or r["country"]==country) and (not module or r["module"]==module)]
    countries=defaultdict(lambda:dict(jobs=0,frames=0,tsr_targets=0,obj_targets=0,gnd_marking_frames=0))
    modules={m:dict(name=m,jobs=0,frames=0,targets=0,synthetic_frames=0,marking_pixels=0) for m in ("TSR","OBJ","GND")}
    classes={m:Counter() for m in modules}
    for r in rows:
        if module and r["module"]!=module:continue
        c=countries[r["country"]];c["jobs"]+=1;c["frames"]+=r["frames"]
        c[{"TSR":"tsr_targets","OBJ":"obj_targets","GND":"gnd_marking_frames"}[r["module"]]]+=r["synthetic_frames"] if r["module"]=="GND" else r["targets"]
    planned=actual=0
    for r in chosen:
        m=modules[r["module"]];m["jobs"]+=1
        for key in ("frames","targets","synthetic_frames","marking_pixels"):m[key]+=r[key]
        classes[r["module"]].update(r["classes"])
        if r["module"]=="TSR":
            p=number(r["meta"].get("targets_planned"))
            if p:planned+=p;actual+=r["targets"]
    cats=Counter()
    for name,n in classes["TSR"].items():cats[tsr_category(name)]+=n
    def dist(counts):return [dict(name=k,count=v) for k,v in counts.most_common()]
    return dict(ok=True,country=country,module=module,total_jobs=len(chosen),total_frames=sum(r["frames"] for r in chosen),
                total_targets=modules["TSR"]["targets"]+modules["OBJ"]["targets"],
                targets_planned=planned,targets_actual=actual,
                countries=sorted([dict(name=k,**v) for k,v in countries.items()],key=lambda x:-x["frames"]),
                modules=list(modules.values()),tsr_classes=dist(classes["TSR"]),tsr_categories=dist(cats),
                obj_classes=dist(classes["OBJ"]),gnd_classes=dist(classes["GND"]))


def task_outputs(tsr_root):
    return [dict(job=r["job"],module=r["module"],country=r["country"],frames=r["frames"],
                 targets=r["targets"],synthetic_frames=r["synthetic_frames"],classes=list(r["classes"])+([tsr_category(x) for x in r["classes"]] if r["module"]=="TSR" else []),
                 source=r["meta"].get("source") or r["dir"],dataset=r["meta"].get("dataset") or "",created=r["created"])
            for r in inventory(tsr_root)]
