"""Path-based Clip registration for natural-language jobs. Source media stays in place."""
import os
from pathlib import Path
import re

VERSION="scene-source-2"
ROOTS=("/mnt","/data")
DRIVES={"S":"logs_new","V":"done_data_new","W":"Data_Platform","Z":"Data_Platform"}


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


def normalize_paths(value):
    values=value.splitlines() if isinstance(value,str) else value
    if not isinstance(values,list) or not values or len(values)>64:
        raise ValueError("每个任务请填写 1 至 64 条数据路径")
    paths=list(dict.fromkeys(normalize(v) for v in values))
    return paths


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
    return files


def prepare(value,progress,dense=False,sampling=None):
    from raw_intake import VIDEO_EXTS,image_clip_records,revision
    import clip_flow
    import scene_assets as assets
    import sqlite3
    import time
    from contextlib import closing

    paths=normalize_paths(value)
    path=paths[0]
    if sampling is not None:
        sampling=assets.sampling_spec(sampling)
    files=manifest(path,progress)
    if len(paths)>1:
        unique=dict(files)
        for other in paths[1:]:
            unique.update(manifest(other,lambda n,_:progress(len(unique)+n,0)))
        files=list(unique.items())
    catalog=assets.Catalog(clip_flow.ROOT)
    skipped=0
    seen=set()
    checked={}
    progress(0,len(files))

    def images(pictures):
        nonlocal skipped
        items=image_clip_records(pictures[0].parent,pictures)
        if not items and str(pictures[0]).startswith("/mnt/logs_new/"):
            from country_reuse import camera_clips
            items=camera_clips(pictures)
        skipped+=len(pictures)-sum(len(r["frame_paths"]) for r in items)
        if sampling is not None:
            items=sample_images(items,sampling,assets.selected_frames)
        for item in items:
            refs=[[name,checked[name][0]] for name in item["frame_paths"]]
            # Timestamps are part of the identity: equal pixels in another order
            # are not evidence for the same temporal event.
            media=assets.digest(["sequence",[sha for name,sha in refs],item["frame_timestamps"]])
            yield dict(item,asset_id=media,asset_refs=refs,source_revision=media,
                       asset_clip=assets.digest([VERSION,media]+([sampling] if sampling else [])))

    def records():
        pictures=[]
        for n,(name,version) in enumerate(files,1):
            p=Path(name)
            if pictures and pictures[-1].parent!=p.parent:
                yield from images(pictures)
                pictures=[]
            if revision(p)!=version:
                raise ValueError("目录清单已变化，请重新提交")
            sha,rev=catalog.identify(p,lambda:progress(n-1,len(files)))
            checked[name]=(sha,rev)
            if p.suffix.lower() in VIDEO_EXTS:
                if sha not in seen:
                    yield from catalog.video(p,sha,dense=dense,sampling=sampling)
                    seen.add(sha)
            else:
                pictures.append(p)
            progress(n,len(files))
        if pictures:
            yield from images(pictures)

    with closing(sqlite3.connect("")) as stage:
        stage.execute("CREATE TABLE input(src TEXT PRIMARY KEY,name TEXT,video TEXT,a REAL,b REAL,n INT,payload BLOB)")
        for item in records():
            catalog.segment(item)
            stage.execute("INSERT OR IGNORE INTO input VALUES(?,?,?,?,?,?,?)",
                (item["asset_clip"],item["clip_id"],item["video_id"],item["start_timestamp"],item["end_timestamp"],
                 len(item["frame_paths"]),clip_flow.pack(item)))
        total=stage.execute("SELECT count(*) FROM input").fetchone()[0]
        if not total:
            raise ValueError("无可用 Clip。请提供视频或文件名为时间戳的连续图片（每组至少 30 帧）")
        signature=assets.digest([VERSION,[r[0] for r in stage.execute("SELECT src FROM input ORDER BY src")]])
        key=VERSION+":"+signature
        project="场景·"+path.name[:42]+"·"+signature[:16]
        for name,(_,rev) in checked.items():
            if assets.stamp(Path(name).stat())!=rev or Path(name).resolve()!=Path(name):
                raise ValueError("发布前源文件发生变化")
        progress(len(files),len(files))
        with clip_flow.db() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS scene_memberships(asset_clip TEXT,uid TEXT PRIMARY KEY)")
            db.execute("CREATE INDEX IF NOT EXISTS scene_asset_lookup ON scene_memberships(asset_clip)")
            old=db.execute("SELECT project FROM snapshots WHERE stamp=?",(key,)).fetchone()
            if old:
                project=old[0]
            if db.execute("SELECT 1 FROM deleted_projects WHERE project=?",(project,)).fetchone():
                raise ValueError("此路径项目已删除，需重新登记来源")
            db.execute("INSERT OR IGNORE INTO snapshots VALUES(?,?,?)",(project,key,time.time()))
            if db.execute("SELECT stamp FROM snapshots WHERE project=?",(project,)).fetchone()[0]!=key:
                raise ValueError("路径项目冲突")
            for src,name,video,a,b,n,payload in stage.execute("SELECT * FROM input"):
                uid=assets.digest([signature,src])
                db.execute("INSERT OR IGNORE INTO clips(id,project,name,video,start,end,n,status,judged,tags,active,src_hash) VALUES(?,?,?,?,?,?,?,'PENDING',0,'{}',1,?)",
                           (uid,project,name,video,a,b,n,src))
                db.execute("INSERT OR IGNORE INTO detail(id,payload) VALUES(?,?)",(uid,payload))
                db.execute("INSERT OR IGNORE INTO scene_memberships VALUES(?,?)",(src,uid))
                # Other immutable collections may contain the same clip. Preserve
                # their IDs and tags, replacing only verified media references.
                for prev in db.execute("""SELECT c.id,d.payload FROM scene_memberships m JOIN clips c
                    ON c.id=m.uid AND c.src_hash=m.asset_clip JOIN detail d ON d.id=c.id
                    WHERE m.asset_clip=? AND c.active=1""",(src,)).fetchall():
                    if prev[1]!=payload:
                        db.execute("UPDATE detail SET payload=? WHERE id=?",(payload,prev[0]))
                        db.execute("UPDATE clips SET name=?,video=? WHERE id=?",(name,video,prev[0]))
            if db.execute("SELECT count(*) FROM clips WHERE active=1 AND project=?",(project,)).fetchone()[0]!=total:
                raise ValueError("已有路径项目不完整")
        return project,total,len(files),skipped


def sample_images(items,sampling,select):
    """Keep the cadence across the original chunk boundaries within each sequence."""
    segments=[]
    for item in items:
        if not segments or item["start_timestamp"]-segments[-1][-1]["end_timestamp"]>2:
            segments.append([])
        segments[-1].append(item)
    fields=("frame_timestamps","frame_paths","source_frame_indices")
    for segment in segments:
        seq={k:[v for item in segment for v in item[k]] for k in fields}
        indices=select(seq["frame_timestamps"],sampling)
        parts=(len(indices)+49)//50
        for i in range(parts):
            ids=indices[i*len(indices)//parts:(i+1)*len(indices)//parts]
            result=dict(segment[0],source_sampling=sampling)
            for k in fields:
                result[k]=[seq[k][j] for j in ids]
            result.update(start_timestamp=result["frame_timestamps"][0],end_timestamp=result["frame_timestamps"][-1],
                          clip_id=segment[0]["clip_id"]+"-"+str(i))
            yield result
