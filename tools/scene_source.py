"""Path-based Clip registration for natural-language jobs. Source media stays in place."""
import hashlib
import os
from pathlib import Path
import re

VERSION="scene-source-1"
ROOTS=("/mnt","/data")
DRIVES={"V":"done_data_new","W":"Data_Platform","Z":"Data_Platform"}


def normalize(value):
    if not isinstance(value,str) or not value.strip() or len(value)>2048 or not value.isprintable():
        raise ValueError("请填写服务器可访问的数据路径")
    value=value.strip().strip('"').replace("\\","/")
    if ".." in value.split("/") or "/.ad-ref-v1/" in value:
        raise ValueError("路径中不能有上级目录或虚拟帧引用")
    if value.startswith("//"):
        parts=value[2:].split("/")
        if len(parts)<2 or not all(parts[:2]):
            raise ValueError("请填写完整网盘路径")
        value="/mnt/"+"/".join(parts[1:])
    elif re.match("^[a-zA-Z]:/",value):
        share=DRIVES.get(value[0].upper())
        if not share:
            raise ValueError("本机盘符不可用，请填写网盘 UNC 或服务器挂载路径")
        value="/mnt/"+share+"/"+value[3:]
    if not os.path.isabs(value):
        raise ValueError("需要绝对路径")
    path=Path(value).resolve()
    if not any(Path(r) in path.parents for r in ROOTS):
        raise ValueError("请选择 /mnt 或 /data 下的媒体路径")
    if not (path.is_dir() or path.is_file()):
        raise ValueError("服务器无法访问路径，请检查挂载和权限")
    return path


def manifest(path,progress):
    from raw_intake import IMAGE_EXTS,VIDEO_EXTS,revision
    files=[]
    def failed(exc):
        raise ValueError("无法读取部分目录，请检查权限") from exc
    def add(p):
        if p.suffix.lower() in VIDEO_EXTS|IMAGE_EXTS and not p.is_symlink() and p.is_file():
            if p.resolve()!=p:
                raise ValueError("目录发生变化，请重新提交")
            files.append((str(p),revision(p)))
    if path.is_file():
        if path.suffix.lower() not in VIDEO_EXTS:
            raise ValueError("单文件请指定视频，连续图片请指定目录")
        add(path)
    else:
        for folder,dirs,names in os.walk(path,onerror=failed):
            dirs[:]=sorted(n for n in dirs if not n.startswith(".") and not (Path(folder)/n).is_symlink())
            for name in sorted(names):
                if not name.startswith("."):
                    add(Path(folder)/name)
                if len(files)%128==0 and files:
                    progress(len(files),0)
    if not files:
        raise ValueError("未发现支持的视频或图片序列")
    h=hashlib.sha256(VERSION.encode())
    for name,stamp in files:
        h.update(os.fsencode(name)+b"\0"+stamp.encode()+b"\0")
    return files,h.hexdigest()


def prepare(value,progress):
    from raw_intake import VIDEO_EXTS,decode_video,image_clip_records,revision
    import clip_flow
    source=normalize(value)
    files,signature=manifest(source,progress)
    project="场景·"+source.name[:42]+"·"+signature[:16]
    stamp=VERSION+":"+signature
    with clip_flow.db() as db:
        existing=db.execute("SELECT stamp FROM snapshots WHERE project=?",(project,)).fetchone()
        if existing:
            if existing[0]!=stamp:
                raise ValueError("路径项目冲突")
            total=db.execute("SELECT count(*) FROM clips WHERE project=? AND active=1",(project,)).fetchone()[0]
            if total:
                return project,total,len(files),0
    progress(0,len(files))
    def records():
        pictures=[]
        for n,(name,version) in enumerate(files,1):
            path=Path(name)
            if path.is_symlink() or path.resolve()!=path or revision(path)!=version:
                raise ValueError("源文件已变化，请重新创建任务")
            if pictures and pictures[-1].parent!=path.parent:
                yield from images(pictures)
                pictures=[]
            if path.suffix.lower() in VIDEO_EXTS:
                yield from decode_video(path)
            else:
                pictures.append(path)
            progress(n,len(files))
        if pictures:
            yield from images(pictures)
    skipped=0
    def images(pictures):
        nonlocal skipped
        result=image_clip_records(pictures[0].parent,pictures)
        skipped+=len(pictures)-sum(len(x["frame_paths"]) for x in result)
        return result
    # Stage on disk, so an invalid path or pause cannot publish a partial project.
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect("")) as stage:
        stage.execute("CREATE TABLE input(uid TEXT PRIMARY KEY, name TEXT, video TEXT, a REAL, b REAL, n INT, src TEXT, payload BLOB)")
        for item in records():
            payload=clip_flow.pack(item)
            src=hashlib.sha256(payload).hexdigest()
            uid=hashlib.sha256((project+"\0"+src).encode()).hexdigest()
            stage.execute("INSERT INTO input VALUES(?,?,?,?,?,?,?,?)",
                (uid,item["clip_id"],item["video_id"],item["start_timestamp"],item["end_timestamp"],
                 len(item["frame_paths"]),src,payload))
        total=stage.execute("SELECT count(*) FROM input").fetchone()[0]
        if not total:
            raise ValueError("无可用 Clip。请提供视频或文件名为时间戳的连续图片（每组至少 30 帧）")
        progress(len(files),len(files))
        import time
        with clip_flow.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM deleted_projects WHERE project=?",(project,)).fetchone():
                raise ValueError("此路径项目已删除，需重新登记来源")
            db.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?,?)",(project,stamp,time.time()))
            if db.execute("SELECT stamp FROM snapshots WHERE project=?",(project,)).fetchone()[0]!=stamp:
                raise ValueError("路径项目冲突")
            for uid,name,video,a,b,n,src,payload in stage.execute("SELECT * FROM input"):
                db.execute("INSERT OR IGNORE INTO clips(id,project,name,video,start,end,n,status,judged,tags,active,src_hash) VALUES(?,?,?,?,?,?,?,'PENDING',0,'{}',1,?)",
                           (uid,project,name,video,a,b,n,src))
                db.execute("INSERT OR IGNORE INTO detail(id,payload) VALUES(?,?)",(uid,payload))
            if db.execute("SELECT count(*) FROM clips WHERE active=1 AND project=?",(project,)).fetchone()[0]!=total:
                raise ValueError("已有路径项目不完整")
        return project,total,len(files),skipped
