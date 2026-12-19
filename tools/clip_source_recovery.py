"""Recover stale legacy extraction paths from uniquely identified original videos."""
import collections
import fcntl
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
import zlib
from functools import lru_cache
from pathlib import Path

import cv2
import clip_flow as flow


def revision(path):
    stat=path.stat()
    return f"{stat.st_size}:{stat.st_mtime_ns}"


@lru_cache(maxsize=32)
def video_index(directory):
    result=collections.defaultdict(list)
    base=Path(directory)
    for root,dirs,files in os.walk(base):
        if len(Path(root).relative_to(base).parts)>=3:dirs[:]=[]
        for name in files:
            if Path(name).suffix.lower() in (".avi",".mp4",".mkv",".mov"):
                result[name].append(Path(root)/name)
    return result


def relocate(original):
    original=Path(original)
    if original.is_file():return original
    for i,part in enumerate(original.parts):
        if not re.fullmatch(r"20\d{6}",part):continue
        root=Path(*original.parts[:i])
        if not str(root).startswith("/mnt/logs_new/"):continue
        moved=root/part[:4]/str(int(part[4:6]))/part
        if not moved.is_dir():continue
        # The reorganization stores the original camera AVI under a sensor
        # directory and acquisition subfolder. Match the exact basename only.
        camera=moved/"vin_device_2M"
        directory=camera if "CAM-2M" in str(original) and camera.is_dir() else moved
        matches=[p for p in video_index(str(directory)).get(original.name,[]) if p.is_file()]
        if len(matches)==1:return matches[0]
        if matches:
            if len({p.stat().st_size for p in matches})==1:
                digests=[]
                for path in matches:
                    sha=hashlib.sha256()
                    with path.open("rb") as file:
                        for chunk in iter(lambda:file.read(4*1024*1024),b""):sha.update(chunk)
                    digests.append(sha.hexdigest())
                if len(set(digests))==1:
                    # Equal bytes are equivalent; prefer the acquisition directory.
                    return sorted(matches,key=lambda p:(not p.parent.name.startswith(part),str(p)))[0]
            raise ValueError("原始视频同名文件内容不唯一")
    raise FileNotFoundError("无法定位原始视频: "+str(original))


def frame_indices(item,project):
    stem=Path(item["video_id"]).stem
    pattern=re.compile(re.escape(stem)+r"_(\d{6,})\.(?:jpg|jpeg|png)$",re.IGNORECASE)
    paths=item.get("frame_paths",[])
    ids=item.get("frame_ids") or [None]*len(paths)
    if len(paths)!=len(ids):raise ValueError("历史帧索引长度不一致")
    entries={}
    sequence=[]
    metadata=None
    try:
        for path,vector in zip(paths,ids):
            match=pattern.fullmatch(Path(path).name)
            if match:
                index=int(match.group(1))
            else:
                # Older extracted file names encode a sample number. Resolve the
                # actual source-frame index from the legacy metadata, never guess.
                if metadata is None:
                    metadata=sqlite3.connect("file:/opt/ad_mining/workspace/mining.db?mode=ro",uri=True)
                row=metadata.execute("""SELECT a.image_path,a.frame_index,a.asset_metadata FROM assets a
                    JOIN projects p ON p.id=a.project_id WHERE p.name=? AND a.vector_id=?""",(project,vector)).fetchone()
                if not row or row[0]!=path or row[1] is None:
                    raise ValueError("历史图片缺少可验证的源帧元数据")
                source=json.loads(row[2] or "{}").get("video_source",{})
                if source.get("video_path")!=item["video_id"] or source.get("frame_index")!=row[1]:
                    raise ValueError("历史抽帧元数据与原录像不一致")
                index=int(row[1])
            sequence.append(index)
            if index not in entries:
                entries[index]=dict(path=path,vector_id=vector,aliases=[path])
            else:
                entries[index]["aliases"].append(path)
                if match:
                    entries[index]["path"]=path
                    entries[index]["vector_id"]=vector
    finally:
        if metadata is not None:metadata.close()
    if not sequence or sequence!=sorted(sequence):raise ValueError("历史帧编号不完整或非时间顺序")
    indices=sorted(entries)
    return indices,[entries[i] for i in indices]


def recover_video(original,records):
    video=relocate(original)
    version=revision(video)
    key=hashlib.sha256((str(video)+"|"+version).encode()).hexdigest()
    folder=flow.ROOT/"extracted"/"legacy-recovered"/key
    folder.mkdir(parents=True,exist_ok=True)
    cap=cv2.VideoCapture(str(video))
    if not cap.isOpened():raise ValueError("原始视频无法解码")
    try:
        fps=float(cap.get(cv2.CAP_PROP_FPS))
        count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        if not 0<fps<1000 or count<=0:raise ValueError("原始视频元数据无效")
        plans=[]
        for row,item in records:
            try:
                indices,originals=frame_indices(item,row["project"])
                if indices[-1]>=count:raise ValueError("历史帧号超出原始视频范围")
                if item.get("start_timestamp") or item.get("end_timestamp"):
                    if abs(indices[0]/fps-float(item["start_timestamp"]))>max(.25,2/fps) or abs(indices[-1]/fps-float(item["end_timestamp"]))>max(.25,2/fps):
                        raise ValueError("原始视频帧时间与历史索引不一致")
                plans.append((row,item,indices,originals))
            except (ValueError,KeyError) as exc:
                with flow.db() as c:
                    c.execute("INSERT OR REPLACE INTO source_recovery_attempts VALUES(?,?,?,?)",(row["id"],row["src_hash"],str(exc),time.time()))
                print("UNRESOLVED",row["id"],str(exc),flush=True)
        if not plans:return
        existing={}
        for _,_,indices,originals in plans:
            for i,original_frame in zip(indices,originals):
                for candidate in original_frame["aliases"]:
                    if "/.ad-ref-v1/" not in candidate and Path(candidate).is_file():
                        existing[i]=candidate
                        break
        needed={i for _,_,indices,_ in plans for i in indices if i not in existing}
        missing={i for i in needed if not (folder/f"{i:010d}.jpg").is_file() or not cv2.haveImageReader(str(folder/f"{i:010d}.jpg"))}
        if missing:
            for i in range(max(missing)+1):
                if not cap.grab():raise ValueError("原始视频在目标帧之前解码结束")
                if i not in missing:continue
                ok,frame=cap.retrieve()
                if not ok or frame is None:raise ValueError("原始视频目标帧不可解码")
                target=folder/f"{i:010d}.jpg"
                temp=folder/f"{i:010d}.tmp.jpg"
                if not cv2.imwrite(str(temp),frame,[cv2.IMWRITE_JPEG_QUALITY,95]):
                    raise OSError("恢复抽帧写入失败")
                temp.replace(target)
        if revision(video)!=version:raise ValueError("原始视频在恢复期间发生变化")
        with flow.db() as c:
            c.execute("BEGIN IMMEDIATE")
            for row,item,indices,originals in plans:
                if not c.execute("SELECT 1 FROM clips WHERE id=? AND active=1 AND src_hash=?",(row["id"],row["src_hash"])).fetchone():continue
                paths=[existing.get(i,str(folder/f"{i:010d}.jpg")) for i in indices]
                current=c.execute("SELECT state FROM evidence_queue WHERE id=?",(row["id"],)).fetchone()
                if current and current["state"]=="running":continue
                old_map=c.execute("SELECT mapping FROM source_remaps WHERE id=? AND source_hash=?",(row["id"],row["src_hash"])).fetchone()
                previous_paths=json.loads(zlib.decompress(old_map[0]))["frame_paths"] if old_map else item["frame_paths"]
                changed=paths!=previous_paths
                if changed:
                    flow.archive_evidence(c,row["id"])
                    c.execute("DELETE FROM evidence_records WHERE id=?",(row["id"],))
                    c.execute("DELETE FROM verified_facet WHERE id=?",(row["id"],))
                    c.execute("DELETE FROM review_facet WHERE id=?",(row["id"],))
                mapping=dict(video_id=str(video),source_revision=version,frame_paths=paths,
                             source_frame_indices=indices,original_frame_count=len(item["frame_paths"]),
                             original_frame_paths=[x["path"] for x in originals],original_frame_aliases=[x["aliases"] for x in originals],
                             frame_ids=[x["vector_id"] for x in originals],
                             frame_timestamps=[i/fps for i in indices],fps=fps,start_timestamp=indices[0]/fps,end_timestamp=indices[-1]/fps,timestamp_basis="original_frame_index/fps")
                c.execute("INSERT OR REPLACE INTO source_remaps VALUES(?,?,?,?,?,?)",
                          (row["id"],row["src_hash"],original,str(video),flow.pack(mapping),time.time()))
                c.execute("UPDATE clips SET n=? WHERE id=?",(len(paths),row["id"]))
                c.execute("DELETE FROM source_recovery_attempts WHERE id=?",(row["id"],))
                if changed:
                    import clip_refresh
                    clip_refresh.schedule_new(c,row["id"],row["src_hash"],priority=5,force=True)
                else:
                    c.execute("UPDATE evidence_queue SET state='queued',context_state='waiting',priority=min(priority,5),updated=?,error='' WHERE id=? AND state='failed'",(time.time(),row["id"]))
        print("RECOVERED",str(video),len(plans),len(needed),"extracted",len(missing),"existing",len(existing),flush=True)
    finally:
        cap.release()


def run(project=None):
    flow.init()
    cv2.setNumThreads(1)
    with open(flow.ROOT/"source-recovery.lock","a") as own:
        try:fcntl.flock(own,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        with flow.db() as c:
            if project=="all_video":
                where="c.judged=1 AND lower(c.video) LIKE '%.avi'"
                params=()
            elif project:
                where="c.project=? AND c.judged=1"
                params=(project,)
            else:
                where="""c.judged=1 AND c.video IN(SELECT c2.video FROM evidence_queue e JOIN clips c2 USING(id)
                     WHERE e.state='failed' AND e.error LIKE '%原始帧不完整%'
                     AND NOT EXISTS(SELECT 1 FROM source_recovery_attempts a WHERE a.id=c2.id AND a.source_hash=c2.src_hash AND a.updated>?))"""
                params=(time.time()-3600,)
            rows=list(c.execute("""SELECT c.id,c.src_hash,c.video,c.project,d.payload,(SELECT state FROM evidence_queue WHERE id=c.id) AS state,(SELECT mapping FROM source_remaps WHERE id=c.id AND source_hash=c.src_hash) AS current_mapping FROM clips c JOIN detail d USING(id)
                    WHERE c.active=1 AND """+where+" ORDER BY c.video,c.start",params))
        groups=collections.defaultdict(list)
        for row in rows:
            item=json.loads(zlib.decompress(row["payload"]))
            paths=item.get("frame_paths") or []
            if not paths:continue
            if row["current_mapping"] and row["state"]!="failed":
                current=json.loads(zlib.decompress(row["current_mapping"]))
                if current.get("source_frame_indices"):continue
            is_legacy=any(re.fullmatch(r"v\d+_\d+_\d+\.jpg",Path(p).name,re.IGNORECASE) for p in paths[:4])
            def exists(p):
                return Path(str(p).split("/.ad-ref-v1/",1)[0]).is_file()
            if not is_legacy and exists(paths[0]) and exists(paths[-1]) and (row["state"]!="failed" or all(exists(p) for p in paths)):continue
            groups[row["video"]].append((row,item))
        for original,records in groups.items():
            try:recover_video(original,records)
            except (OSError,ValueError,KeyError,cv2.error) as exc:
                print("UNRESOLVED",original,str(exc),flush=True)
                with flow.db() as c:
                    c.executemany("INSERT OR REPLACE INTO source_recovery_attempts VALUES(?,?,?,?)",
                                  [(r["id"],r["src_hash"],str(exc),time.time()) for r,_ in records])
                    c.executemany("UPDATE evidence_queue SET error=? WHERE id=? AND state='failed'",[("Clip 原始帧不完整：源恢复失败 "+str(exc),r["id"]) for r,_ in records])


if __name__=="__main__":
    run(sys.argv[1] if len(sys.argv)>1 else None)
