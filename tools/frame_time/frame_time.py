"""Time-based sampling adapter for version-pinned FrameScreen workers."""
import calendar
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from decimal import Decimal, InvalidOperation

NS=10**9
UNITS={"frame":0,"s":1,"min":60,"h":3600}


def validate(spec):
    if not isinstance(spec,dict) or set(spec)!={"unit","value"}:
        raise ValueError("抽取间隔需要数值和单位")
    unit,n=spec["unit"],spec["value"]
    if not isinstance(unit,str) or unit not in UNITS or type(n)!=int or not 1<=n<=9007199254740991:
        raise ValueError("抽取间隔须为正整数，单位为帧、秒、分钟或小时")
    return n*UNITS[unit]*NS


def timestamp(path):
    name=Path(path).stem
    # Epoch seconds (including fractional seconds), milliseconds, microseconds, nanoseconds.
    for token in re.findall(r"(?<!\d)(?:\d{19}|\d{16}|\d{13}|\d{10}(?:\.\d{1,9})?)(?!\d)",name):
        n=int(Decimal(token)*NS) if "." in token else int(token)*10**(19-len(token))
        if 946684800*NS<=n<4102444800*NS:
            return n
    match=re.search(r"(?<!\d)(20\d{6})[-_T]?(\d{6})(?:[._-](\d{3,9}))?(?!\d)",name)
    if match:
        try:
            secs=calendar.timegm(time.strptime(match[1]+match[2],"%Y%m%d%H%M%S"))
            return secs*NS+int((match[3] or "0").ljust(9,"0"))
        except ValueError:
            pass
    try:
        from PIL import Image
        with Image.open(path) as im:
            exif=im.getexif()
            tag=exif.get_ifd(34665).get(36867) or exif.get(36867)
            if tag:
                return calendar.timegm(time.strptime(tag,"%Y:%m:%d %H:%M:%S"))*NS
    except (OSError,ValueError,AttributeError,TypeError):
        pass
    raise ValueError("图片缺少可靠拍摄时间，请改用按帧抽取："+Path(path).name)


def select(rows,step):
    """One first available frame on or after each boundary. Skip empty windows."""
    due=None
    for stamp,path in rows:
        if due is None:
            due=stamp
        if stamp>=due:
            yield path
            due+=((stamp-due)//step+1)*step


def video_clock(path):
    # Use presentation timestamps including variable frame rates. Never infer a nominal FPS.
    args=["ffprobe","-v","error","-protocol_whitelist","file","-select_streams","v:0",
          "-show_frames","-show_entries","frame=best_effort_timestamp_time,pkt_duration_time",
          "-of","compact=p=0:nk=0",str(path)]
    with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True) as proc:
        try:
            for line in proc.stdout:
                values=dict(pair.split("=",1) for pair in line.strip().split("|") if "=" in pair)
                if "best_effort_timestamp_time" not in values:
                    continue
                try:
                    t=int(Decimal(values["best_effort_timestamp_time"])*NS)
                    duration=values.get("pkt_duration_time","0")
                    yield t,0 if duration=="N/A" else int(Decimal(duration)*NS)
                except (InvalidOperation,OverflowError,ValueError):
                    raise ValueError("视频帧时间戳无效："+Path(path).name)
            if proc.wait():
                raise ValueError("视频时间读取失败："+Path(path).name)
        finally:
            if proc.poll() is None:
                proc.terminate()


def media(files,kind,reader,step):
    offset=0
    due=None
    if kind==1:
        # Segments may be named in non-chronological order.
        ordered=[]
        for path in files:
            stamp=reader.version(path)
            cap=reader.capture(path)
            try:
                ordered.append((cap.frames[0].ns,path,stamp))
            finally:
                cap.release()
    else:
        ordered=[(0,path,reader.version(path)) for path in files]
    for _,path,stamp in sorted(ordered):
        key=reader.source_id(path)
        cap=reader.capture(path) if kind==1 else None
        try:
            pts=((frame.ns,0) for frame in cap.frames) if cap else video_clock(path)
            origin=last=delta=None
            for i,(t,duration) in enumerate(pts):
                if origin is None:
                    origin=t
                if last is not None:
                    delta=t-last
                    if delta<=0:
                        raise ValueError("视频时间戳不连续："+Path(path).name)
                last=t
                clock=t if kind==1 else offset+t-origin
                if due is None:
                    due=clock
                if clock>=due:
                    yield reader.video_ref(path,stamp,i,f"{key}_{i:010d}.jpg")
                    due+=((clock-due)//step+1)*step
            if last is None:
                raise ValueError("视频缺少可用时间信息："+Path(path).name)
            if kind!=1:
                if not duration and not delta and path!=ordered[-1][1]:
                    raise ValueError("视频缺少片段时长："+Path(path).name)
                offset+=last-origin+(duration or delta or 0)
            if reader.version(path)!=stamp:
                raise ValueError("抽取期间源文件发生变化")
        finally:
            if cap:cap.release()


def project_times(rows,step):
    groups={}
    for path,meta in rows:
        try:
            src=json.loads(meta or "{}").get("video_source") or {}
            video=src.get("video_path") or src.get("video_filename")
            if video and src.get("timestamp") is not None:
                value=int(Decimal(str(src["timestamp"]))*NS)
                if value<0:raise ValueError()
            else:
                video=None
                value=timestamp(path)
        except (InvalidOperation,AttributeError,TypeError,ValueError,OverflowError) as exc:
            raise ValueError("项目素材缺少可靠时间，请改用按帧抽取："+Path(path).name) from exc
        groups.setdefault(video,[]).append((value,path))
    for rows in groups.values():
        yield from select(sorted(rows),step)


def m57_images(root,step):
    """Avoid a network stat/resolve per JPG in an extracted 2M camera tree."""
    folder=root/"Vin_device_2M"/"cam_st_x2f_front"
    if not folder.is_dir() or folder.is_symlink() or root not in folder.resolve().parents:
        return None
    def scan(base):
        with os.scandir(base) as entries:
            for e in entries:
                if e.is_dir(follow_symlinks=False):
                    yield from scan(e.path)
                elif e.name.lower().endswith((".jpg",".jpeg",".png",".webp")) and e.is_file(follow_symlinks=False):
                    m=re.fullmatch(r"\d+_(\d{13})_\d+_\d+\.[^.]+",e.name)
                    yield (int(m[1])*1000000 if m else timestamp(e.path)),e.path
    rows=sorted(scan(folder))
    if not rows:return None
    chosen=[]
    for p in select(rows,step):
        path=Path(p)
        if path.is_symlink() or folder.resolve() not in path.resolve().parents or not path.is_file():
            raise ValueError("抽取时图片路径已变化")
        chosen.append(p)
    return len(rows),chosen


def inputs(screen,cfg):
    spec=cfg["interval"]
    step=validate(spec)
    if cfg.get("project"):
        yield from project_times(screen.project_paths(cfg),step)
        return
    import source_frames
    sources=cfg["sources"]=[]
    formats=[]
    for root in screen.directory_roots(cfg):
        quick=m57_images(root,step)
        try:
            if quick:
                (kind,unmarked),files=(0,False),quick[1]
            else:
                (kind,unmarked),files=screen.scene_files(root)
        except screen.EmptySource:
            continue
        fmt=("image","VIN","video")[kind]
        if fmt not in formats:formats.append(fmt)
        sources.append(dict(path=str(root),source_files=quick[0] if quick else len(files),selected_2m=not unmarked,source_format=fmt))
        cfg.update(source_files=sum(s["source_files"] for s in sources),source_format=" / ".join(formats),
                   selected_2m=all(s["selected_2m"] for s in sources))
        if quick:
            yield from files
        elif kind==0:
            yield from select(sorted((timestamp(p),p) for p in files),step)
        else:
            yield from media(files,kind,source_frames.reader(),step)
    if not sources:raise screen.EmptySource("所选目录中没有可用素材")


def submit(screen,body):
    """Only instantiate an isolated submitter for a new interval request."""
    spec=body["interval"]
    seconds=validate(spec)
    if body.get("action")!="search" or body.get("per_second") or body.get("road_sampling"):
        raise ValueError("抽取策略冲突")
    if not seconds and spec["value"]<=1000:
        return screen.command(dict(body,stride=spec["value"],per_second=False))
    module=importlib.util.spec_from_file_location("_interval_screen",screen.__file__)
    scoped=importlib.util.module_from_spec(module)
    module.loader.exec_module(scoped)
    scoped.ROOT,scoped.PYTHON=screen.ROOT,screen.PYTHON
    start=scoped.start
    def launch(folder,state,action,*args,**kwargs):
        cfg=state["config"]
        cfg.update(interval=spec,stride=1 if seconds else spec["value"],per_second=False)
        scoped.dump(folder/"config.json",cfg)
        return start(folder,state,action,*args,**kwargs)
    scoped.start=launch
    return scoped.command(dict(body,stride=1,per_second=False))


def bind_engine(worker):
    # Resolve the SDK belonging to the active GPU service, without changing other workers.
    if Path(worker).resolve()!=Path("/opt/ue5_synth/tools/frame_screen.py"):
        return
    import hashlib,importlib.util
    config=json.loads(Path("/opt/ue5_synth/dashboard/scene_panel.json").read_bytes())
    raw=Path(config["registry"]).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=config["pin"]:
        raise RuntimeError("感知服务登记已变更")
    profile=json.loads(raw)["profiles"]["production"]
    tools=Path(profile["tools"])
    env={}
    for file in (Path("/etc/ue5-perception.env"),tools.parent/"engine.env"):
        env.update(line.split("=",1) for line in file.read_text().splitlines() if line and not line.startswith("#"))
    if env["PERCEPTION_BUILD"]!=profile["build"]:
        raise RuntimeError("生产模型与登记不匹配")
    os.environ.update(env)
    os.environ.update(PERCEPTION_REQUIRE_SERVICE="1",PERCEPTION_SOCKET=profile["socket"],
                      AD_VIN_DISK_CACHE="0",HF_HUB_OFFLINE="1")
    # Load the complete matching model client stack, not a mix of local CUDA
    # condition code and the CPU RPC encoder. Keep the current scheduler and scan logic.
    sys.path.insert(0,str(tools))
    try:
        for name in ("perception_pipeline","perception_rpc","perception_engine",
                     "perception_objects","frame_condition","frame_recall"):
            module=importlib.import_module(name)
            if Path(module.__file__).resolve()!=tools/(name+".py"):
                raise RuntimeError("感知 SDK 路径冲突："+name)
        core=sys.modules["perception_pipeline"]
        if core.release_id()!=profile["build"] or core.WORLD not in core.DETECTORS or core.SIGLIP not in core.ENCODERS:
            raise RuntimeError("生产感知组件校验失败")
    finally:
        sys.path.pop(0)
    # This client requires the newer router API, even for a non-bump task.
    router=Path(config["release"])/"tools"/"bump_stream.py"
    if hashlib.sha256(router.read_bytes()).hexdigest()!=config["files"][router.name]:
        raise RuntimeError("抽帧辅助组件校验失败")
    spec=importlib.util.spec_from_file_location("bump_stream",router)
    stream=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stream)
    if not hasattr(stream,"bind_router"):
        raise RuntimeError("抽帧路由接口版本不兼容")
    sys.modules["bump_stream"]=stream


def run(worker,key,action):
    bind_engine(worker)
    import frame_cached_worker
    sys.path.insert(0,str(Path(worker).resolve().parent))
    import frame_screen as screen
    if (Path(screen.__file__).resolve()!=Path(worker).resolve() or
            screen.job(key).resolve()!=Path.cwd() or action!="search"):
        raise ValueError("invalid interval worker")
    cfg=screen.load(Path.cwd()/"config.json")
    spec=cfg["interval"]
    if validate(spec):
        if cfg["stride"]!=1 or cfg.get("per_second"):
            raise ValueError("无效时间间隔配置")
        screen.inputs=lambda conf:inputs(screen,conf)
        if hasattr(screen,"ScanHistory"):
            native=screen.ScanHistory
            class TimedHistory(native):
                def __init__(self,db,config,status):
                    super().__init__(db,dict(config,stride="time:"+str(validate(config["interval"]))),status)
            screen.ScanHistory=TimedHistory
    if (cfg["mode"]=="object" and os.getenv("FRAME_INFERENCE_CACHE","1")!="0"
            and not cfg.get("paint_trial") and not cfg.get("bump_stream")):
        frame_cached_worker.run(worker,key,action)
    else:
        screen.worker(key,action)


if __name__=="__main__":
    run(*sys.argv[1:])
