"""Deterministic, road-aware sampling for extracted 2M camera frames."""
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import uuid

VERSION="road-sampling-1.0"
PROMPTS=["a dashcam on a controlled access motorway with divided carriageways and metal barriers",
         "driving on a wide rural freeway with a hard shoulder and no intersections",
         "highway with motorway lanes, a median barrier and distant traffic",
         "driving on an urban street lined with buildings and sidewalks",
         "a city road with intersections and traffic lights",
         "a residential street in town with houses next to the road",
         "a narrow rural road without a median","a two lane undivided road in the countryside",
         "driving through a village on a local road"]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp(file):
    return int(os.path.basename(file).split("_")[1])


def plan(paths,roads,highway=10,urban=3):
    if any(type(v) is not int or not 1<=v<=1000 for v in (highway,urban)):
        raise ValueError("invalid sampling ratio")
    if roads["prompts"]!=PROMPTS:
        raise ValueError("road prompt version changed")
    groups={}
    for path in paths:
        groups.setdefault(os.path.dirname(path),[]).append(path)
    windows={(r["parent"],r["start"]):r for r in roads["windows"]}
    if len(windows)!=len(roads["windows"]):
        raise ValueError("duplicate road evidence")
    blocks=[]
    for parent,items in sorted(groups.items()):
        items.sort(key=lambda s:(stamp(s),s))
        for start in range(0,len(items),100):
            block=items[start:start+100]
            row=windows.pop((parent,start))
            if row["path"]!=block[len(block)//2]:
                raise ValueError("road evidence does not match the source")
            scores=row["scores"]
            # Only strong motorway evidence can reduce sampling density.
            if scores and scores[0]-max(scores[1:])>=.012:
                kind="highway"
            elif scores and scores[1]-max(scores[0],scores[2])>=.006:
                kind="urban"
            else:
                kind="uncertain"
            blocks.append((block,kind))
    if windows or not blocks:
        raise ValueError("unmatched road evidence")
    stats={name:dict(frames=0,selected=0) for name in ("highway","urban","uncertain")}
    output=[]
    last=None
    index=0
    for block,kind in blocks:
        every=highway if kind=="highway" else urban
        for f in block:
            key=(os.path.dirname(f),every)
            if last!=key:
                index=0
            if index%every==0:
                output.append(f)
                stats[kind]["selected"]+=1
            index+=1
            last=key
            stats[kind]["frames"]+=1
    if len(set(output))!=len(output):
        raise ValueError("duplicate sampling paths")
    return dict(version=VERSION,hub=roads["source"],source_count=len(paths),stats=stats,
                highway=highway,urban=urban,uncertain=urban,files=output,
                evidence_sha=sha(json.dumps(roads,sort_keys=True).encode()))


def classify(paths,adapter,hub_pin,decode):
    """Use one timestamp-ordered image per 100 extracted frames, at most two per RPC."""
    import numpy as np
    groups={}
    for path in paths:
        groups.setdefault(os.path.dirname(path),[]).append(path)
    windows=[]
    for parent,items in sorted(groups.items()):
        items.sort(key=lambda f:(stamp(f),f))
        for i in range(0,len(items),100):
            block=items[i:i+100]
            windows.append(dict(parent=parent,start=i,path=block[len(block)//2]))
    for i in range(0,len(windows),2):
        rows=windows[i:i+2]
        views=[decode(row["path"]) for row in rows]
        valid=[v for v in views if v is not None]
        scores=iter(adapter.contrast(valid,PROMPTS)) if valid else iter([])
        for row,view in zip(rows,views):
            row["scores"]=np.asarray(next(scores)).reshape(3,3).mean(1).tolist() if view is not None else None
    return dict(prompts=PROMPTS,source=hub_pin,windows=windows)


def validate(folder,cfg):
    raw=(folder/"road-plan.json").read_bytes()
    pin=cfg["road_sampling"]
    if (sha(raw)!=pin["sha256"] or pin["worker"]!=sha(Path(__file__).read_bytes())
            or cfg.get("fusion_models",{}).get("sampling")!=pin or cfg["stride"]!=1
            or cfg["per_second"] or cfg["expand"] or cfg["incremental"]):
        raise ValueError("道路抽帧策略或任务配置发生变化")
    value=json.loads(raw)
    if value["version"]!=VERSION or value["hub"]!=cfg["tsr_hub"] or not value["files"]:
        raise ValueError("道路抽帧版本不一致")
    root=Path(cfg["source_root"])
    for file in value["files"]:
        path=Path(file)
        if root not in path.parents or ".." in path.parts or path.suffix.lower() not in (".jpg",".jpeg",".png"):
            raise ValueError("抽帧引用越界")
    return value


def submit(screen,previous,selection,launcher):
    if previous["state"] in ("queued","running","packing"):
        raise ValueError("原任务尚在运行")
    cfg=previous["config"].copy()
    if (cfg.get("mode")!="object" or not cfg.get("tsr_route") or not cfg.get("selected_2m")
            or cfg.get("source_format")!="image" or len(cfg.get("directories",[]))!=1
            or cfg.get("source_files")!=selection["source_count"]):
        raise ValueError("只允许原始单路径 2M 标牌任务")
    screen.check_tsr(cfg,previous)
    folder=screen.job(uuid.uuid4().hex)
    folder.mkdir(mode=0o700)
    raw=json.dumps(selection,ensure_ascii=False,separators=(",",":")).encode()
    (folder/"road-plan.json").write_bytes(raw)
    binding=dict(version=VERSION,sha256=sha(raw),worker=sha(Path(__file__).read_bytes()),
                 highway=selection["highway"],urban=selection["urban"])
    count=len(selection["files"])
    cfg.update(road_sampling=binding,source_task=previous["id"],stride=1,per_second=False,
               incremental=False,expand=False,secondary_review=False,source_files=count,
               reuse_tags=False,limit=0,goals={},fusion_models={"sampling":binding},
               task_name=f'{cfg["group_name"]} · 交通标牌 · 仅主检 · 高速{binding["highway"]}抽1 城区{binding["urban"]}抽1')
    for key in ("previous_job","previous_scan_key","previous_scanned","feedback_counts"):
        cfg.pop(key,None)
    validate(folder,cfg)
    screen.dump(folder/"config.json",cfg)
    state=dict(id=folder.name,created=time.time(),state="queued",planned=count,scanned=0,matched=0,
               unreadable=0,duplicates=0,config=cfg)
    screen.PYTHON=str(launcher)
    screen.start(folder,state,"search")
    return state


def run(worker,key,action):
    # Compatibility entry point for the immutable RC3 SDK. Only the list of
    # frame references changes; prediction and checkpoint code remain pinned.
    sys.path.insert(0,str(Path(worker).resolve().parent))
    import frame_screen as screen
    if Path(screen.__file__).resolve()!=Path(worker).resolve() or screen.job(key).resolve()!=Path.cwd():
        raise ValueError("worker mismatch")
    def frozen_inputs(cfg):
        yield from validate(screen.job(key),cfg)["files"]
    screen.inputs=frozen_inputs
    screen.worker(key,action)


if __name__=="__main__":
    run(*sys.argv[1:])
