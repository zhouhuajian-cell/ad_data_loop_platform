"""Standalone original-frame retrieval. No Clip mutations, pool writes or rendering."""
import base64, contextlib, hashlib, io, json, os, re, subprocess, sys, time, uuid, zipfile
from pathlib import Path
if __package__:
    from . import frame_tags, tsr_mining
else:
    import frame_tags, tsr_mining

if __package__:
    from . import perception_pipeline as core
else:
    import perception_pipeline as core

ROOT=Path(os.environ.get("FRAME_SCREEN_DIR","/data/avsynth/state/frame_screen"))
POLICY="frame-screen-1.9"
ROAD_PREVIEW_POLICY="frame-screen-2.0-rc2"
FUSION_POLICY="frame-screen-2.2-rc2"
ROAD_EVIDENCE_POLICY="frame-screen-2.2-rc4"
LANE_FORK="实线分叉虚线"
def paint_catalog():
    if __package__:
        from .gnd_taxonomy import capabilities
    else:
        from gnd_taxonomy import capabilities
    return capabilities()
from perception_engine import LABELS, MODEL, ObjectEncoder, read_image
PYTHON="/opt/ad_mining/venv/bin/python"


def dump(path,data):
    tmp=path.with_suffix("."+uuid.uuid4().hex+".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False),encoding="utf8")
    os.replace(tmp,path)


def load(path):
    return json.loads(path.read_bytes())


def job(key):
    if not re.fullmatch("[0-9a-f]{32}",str(key)):raise ValueError("无效任务")
    return ROOT/key


def source_dir(value):
    from mining_bridge import _win_to_linux_path
    text=_win_to_linux_path(value)
    if text.startswith("//192.168.20.206/"):text="/mnt/"+text.split("/",3)[3]
    path=Path(text).resolve()
    if not any(str(path).startswith(prefix) for prefix in ("/mnt/","/data/test_data/","/opt/ad_mining/workspace/")) or not path.is_dir():
        raise ValueError("请选择挂载的场景主目录")
    return path


def sample_project(rows):
    """Use original video time, even when the image index is already subsampled."""
    sampled={}
    fallback=0
    for path,metadata in rows:
        try:
            src=json.loads(metadata or "{}")["video_source"]
            video=src.get("video_path") or src.get("video_filename")
            if not video:raise ValueError()
            stamp=src.get("timestamp")
            second=int(float(stamp)) if stamp is not None else int(src["frame_index"])//10
            if second<0:raise ValueError()
        except (AttributeError,KeyError,ValueError,TypeError,OverflowError):
            if fallback%10==0:yield path
            fallback+=1
            continue
        # Project ingestion can revisit older seconds out of order.
        key=(video,second//64)
        bit=1<<(second%64)
        if sampled.get(key,0)&bit:continue
        sampled[key]=sampled.get(key,0)|bit
        yield path


def inputs(cfg):
    if cfg.get("project") and cfg.get("per_second"):
        yield from sample_project(project_paths(cfg))
    elif cfg.get("project"):
        for path,_ in project_paths(cfg):yield path
    else:
        roots=directory_roots(cfg)
        if len(roots)==1:
            yield from directory_frames(roots[0],cfg)
            return
        sources=cfg["sources"]=[]
        formats=[]
        produced=False
        cfg["unreadable_videos"]=0
        import itertools
        step=1 if cfg.get("per_second") else cfg.get("stride",1)
        for root in roots:
            part=dict(path=str(root),per_second=cfg.get("per_second",False))
            if cfg.get("shared_fusion"):
                part["shared_fusion"]=cfg["shared_fusion"]
            sources.append(part)
            try:
                stream=itertools.islice(directory_frames(root,part),0,None,step)
                first=next(stream,None)
            except EmptySource:
                part["source_files"]=0
                continue
            except UnreadableSource:
                first=None
                cfg["unreadable_videos"]+=part["unreadable_videos"]
            if part["source_format"] not in formats:formats.append(part["source_format"])
            cfg.update(source_format=" / ".join(formats),source_files=sum(s["source_files"] for s in sources),
                       selected_2m=all(s.get("selected_2m") for s in sources if s["source_files"]))
            if first is not None:
                produced=True
                try:
                    yield first
                    yield from stream
                finally:
                    cfg["unreadable_videos"]=sum(s.get("unreadable_videos",0) for s in sources)
        if not formats:raise EmptySource("所有目录都没有支持的图片、VIN 或视频")
        if not produced:raise UnreadableSource("所有目录的视频均不可读，请检查源文件")


class IndexedPath(str):
    """Carry the stable asset key across sampling without a per-path lookup."""


def project_paths(cfg):
    if cfg.get("project"):
        from mining_bridge import _ro_conn, MINING_DB
        with contextlib.closing(_ro_conn(MINING_DB)) as db:
            p=db.execute("SELECT id FROM projects WHERE name=?",(cfg["project"],)).fetchone()
            if not p:raise ValueError("未知项目")
            cursor=0
            while True:
                vector = "vector_id" if cfg.get("context_preview") and (cfg["mode"]=="image" or cfg.get("target")) else "NULL"
                rows=db.execute(f"SELECT rowid,image_path,asset_metadata,asset_id,{vector} FROM assets WHERE project_id=? AND rowid>? AND image_path IS NOT NULL ORDER BY rowid LIMIT 500",(p[0],cursor)).fetchall()
                if not rows:break
                cursor=rows[-1][0]
                for _,path,metadata,asset_id,vector_id in rows:
                    if path:
                        value=IndexedPath(path)
                        value.asset_id=asset_id
                        value.vector_id=vector_id
                        if cfg.get("shared_fusion"):
                            try:
                                video=json.loads(metadata or "{}")["video_source"]
                                if video.get("video_path"):
                                    value.timeline=(video["video_path"],float(video["timestamp"]))
                            except (TypeError,AttributeError,ValueError,KeyError,OverflowError):
                                pass
                        yield value,metadata


_VIDEO_EXTS = (".avi", ".mp4", ".mov", ".mkv", ".m4v", ".webm", ".mpg", ".mpeg",
               ".ts", ".mts", ".m2ts", ".wmv", ".flv", ".3gp", ".3g2", ".asf", ".vob", ".mxf")
_FORMATS = {".jpg":0, ".jpeg":0, ".png":0, ".webp":0, ".vin":1, **dict.fromkeys(_VIDEO_EXTS,2)}
_TWO_M = re.compile(r"(?<![a-z0-9])2m(?:p)?(?![a-z0-9])", re.I)


class EmptySource(ValueError):
    pass


class UnreadableSource(ValueError):
    pass


def unreadable_video(cfg,path,reason):
    cfg["unreadable_videos"]+=1
    cfg.setdefault("first_unreadable_video",path)
    if cfg["unreadable_videos"]<=5:
        cfg.setdefault("video_errors",[]).append(dict(path=str(path),reason=reason))
    print("跳过不可读视频",path,reason,file=sys.stderr,flush=True)


def scene_files(root):
    """One representation for the whole scene, including sibling folders."""
    best = (3, True)
    chosen = []
    def fail(error):
        raise error
    for folder, dirs, files in os.walk(root, onerror=fail):
        dirs.sort()
        for name in sorted(files):
            path = Path(folder) / name
            kind = _FORMATS.get(path.suffix.lower())
            if kind is None or kind > best[0] or path.is_symlink():
                continue
            rank = (kind, not bool(_TWO_M.search(str(path.relative_to(root)))))
            if rank > best or not path.is_file() or root not in path.resolve().parents:
                continue
            if rank < best:
                best = rank
                chosen.clear()
            chosen.append(str(path))
    if not chosen:
        raise EmptySource("目录中没有支持的图片、VIN 或视频（MP4、AVI、MOV、MKV 等）")
    if best[0] == 2:
        # Keep distinct recordings in mixed containers. Prefer the existing AVI
        # representation if the same recording was also transcoded alongside it.
        recordings = {}
        for name in chosen:
            base, ext = os.path.splitext(name)
            recordings[base] = min(recordings.get(base, (len(_VIDEO_EXTS), "")),
                                   (_VIDEO_EXTS.index(ext.lower()), name))
        chosen = [name for _, name in recordings.values()]
    return best, chosen


def directory_frames(root, cfg):
    (kind, unmarked), files = scene_files(root)
    # Direct decoding falls back per input. Never mutate the pinned policy
    # when a directory contains stills or VIN references.
    cfg["source_format"] = ("image", "VIN", None)[kind]
    if kind == 2:
        cfg["source_format"] = " / ".join(sorted({Path(p).suffix[1:].upper() for p in files}))
    cfg["source_files"] = len(files)
    cfg["selected_2m"] = not unmarked
    if kind == 0:
        yield from (files[::10] if cfg.get("per_second") else files)
        return
    import cv2
    import source_frames
    import math
    reader = source_frames.reader()
    cfg["unreadable_videos"] = 0
    cfg.pop("first_unreadable_video",None)
    cfg.pop("video_errors",None)
    produced = False
    for path in files:
        stamp = reader.version(path)
        try:
            cap = reader.capture(path)
        except OSError as exc:
            # Only isolate known container errors. Storage, version drift and
            # missing decoder errors must still stop the scan.
            if (kind!=1 or exc.errno is not None or not str(exc).startswith((
                    "VIN 记录长度异常 @","VIN 图像长度异常 @","VIN 帧尾、时间戳或通道异常 @",
                    "VIN 记录截断","不支持的 VIN 版本或仅含参数的 split 文件","VIN 缺少 VIN/F_H264 前视图像"))
                    or reader.version(path)!=stamp):
                raise
            unreadable_video(cfg,path,str(exc))
            continue
        key = reader.source_id(path)
        try:
            opened = cap.isOpened()
            length = cap.get(cv2.CAP_PROP_FRAME_COUNT) if opened else 0
            count = int(length) if math.isfinite(length) and 0 < length < 2**31 else 0
            original_fps=cap.get(cv2.CAP_PROP_FPS) if opened and (cfg.get("per_second") or cfg.get("shared_fusion")) else None
            fps=original_fps if opened and cfg.get("per_second") else 1
            def frame_ref(index):
                value=reader.video_ref(path, stamp, index, f"{key}_{index:010d}.jpg")
                if cfg.get("shared_fusion") and original_fps and 1<=original_fps<=240:
                    value=IndexedPath(value)
                    value.timeline=((str(path),stamp),index/original_fps)
                return value
            if not 1<=fps<=240:fps=10
            if not count and opened and kind == 2:
                # Some containers have no frame-count header. Discover frames
                # lazily, so a stop or quota can interrupt a long recording.
                index = second = 0
                while cap.grab():
                    if index == math.ceil(second*fps):
                        produced = True
                        yield frame_ref(index)
                        second += 1
                    index += 1
                if index:
                    if reader.version(path) != stamp:
                        raise ValueError(f"视频读取期间源文件已变化 {path}")
                    continue
            if count < 1:
                unreadable_video(cfg,path,"无可解码帧")
                continue
            if reader.version(path) != stamp:
                raise ValueError(f"视频不可读或已变化，未切换其他来源 {path}")
        finally:
            cap.release()
        produced = True
        for sec in range(math.ceil(count/fps)):
            index=math.ceil(sec*fps)
            if index>=count:break
            yield frame_ref(index)
    if not produced:
        raise UnreadableSource("视频无法解码，请检查文件和编码格式，例如 " + str(cfg["first_unreadable_video"]))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def _recent_files(name):
    files=[]
    for path in ROOT.glob("*/"+name):
        with contextlib.suppress(FileNotFoundError):
            files.append((path.stat().st_mtime,path))
    return [path for _,path in sorted(files,reverse=True)]


def reviewed_features(m, cfg):
    """Use only explicit, same-query decisions. Never persist embeddings."""
    if not cfg.get("expand") or not cfg.get("group"):
        return None
    fields = ("group","directory","project","mode","labels","target","condition",
              "exclude","reference_sha256","visual_box","encoder","scene_condition")
    examples, labels, seen = [], [], set()
    for path in _recent_files("approved.json"):
        folder = path.parent
        try:
            prior = load(folder/"config.json")
            if any(prior.get(k)!=cfg.get(k) for k in fields):
                continue
            if directory_list(prior)!=directory_list(cfg):
                continue
            yes = set(load(path))
            no = set(load(folder/"excluded.json")) if (folder/"excluded.json").exists() else set()
            candidates = load(folder/"rows.json")
        except FileNotFoundError:
            continue
        for row in candidates:
            key = row["sha256"]
            if key in seen or key not in yes | no:
                continue
            seen.add(key)
            label = int(key in yes)
            if key in yes & no or labels.count(label)>=24:
                continue
            try:
                raw, image, _ = read_image(row["path"])
            except (ValueError,RuntimeError,OSError):
                continue
            if sha(raw)!=key:
                continue
            image.thumbnail((768,768))
            examples.append(image)
            labels.append(label)
        if len(labels)==48:
            break
    if min(labels.count(0),labels.count(1))<4:
        return None
    import numpy as np
    x=np.vstack([m.features(examples[j:j+6]).cpu().numpy() for j in range(0,len(labels),6)])
    from perception_engine import fit_feedback
    model=fit_feedback(x,labels,guard=True)
    if model.threshold<=0:
        return None
    cfg["feedback_counts"]=[labels.count(1),labels.count(0)]
    return model


def apply_feedback(m, examples, images, hits):
    if examples is None:
        return
    chosen=[i for i,row in enumerate(hits) if row]
    if not chosen:
        return
    views=[]
    for i in chosen:
        view=images[i].copy()
        view.thumbnail((768,768))
        views.append(view)
    features=m.features(views).cpu().numpy()
    scores,cut=examples.predict(features)
    if cut<=0:
        return
    affinity=examples.affinity(features) if m.cfg.get("context_preview") is True else None
    for j,(i,value) in enumerate(zip(chosen,scores)):
        for hit in hits[i]:
            hit["feedback_margin"]=round(float(value)-cut,5)
            if affinity is not None and "rank_score" in hit:
                hit["review_affinity"]=round(float(affinity[j]),5)
                hit["rank_score"]=round(hit["rank_score"]+.06*float(affinity[j]),5)
            if value<cut:
                hit["priority"]=False


class Matcher(ObjectEncoder):
    def __init__(self,cfg,folder):
        super().__init__(cfg)
        from perception_engine import load_static_model
        if cfg.get("target"):
            from perception_engine import ConditionMatcher
            self.condition=ConditionMatcher(self,cfg)
            return
        self.detector,_=load_static_model(list(LABELS.values()))
        import frame_recall
        self.prepare_labels()
        if cfg["mode"]=="image":
            from PIL import Image
            raw=sys.stdin.buffer.read()
            if sha(raw)!=cfg["reference_sha256"]:raise ValueError("参考图校验失败")
            image=Image.open(io.BytesIO(raw)).convert("RGB")
            if cfg.get("visual_box"):
                self.visual_prompt=(image,cfg["visual_box"])
                image=image.crop(cfg["visual_box"])
            self.reference=self.features([image])[0]
            values=(self.reference@self.text.T).cpu().numpy()
            order=values.argsort()
            self.cls=int(order[-1]) if values[order[-1]]-values[order[-2]]>=.008 and order[-1]<len(self.names) else None
            self.original_cls=self.cls
            if self.expand:
                secondary=(self.reference@self.concepts.T).cpu().numpy()
                self.cls=frame_recall.reference_class(values,secondary,len(self.names))
            if self.cls is not None:cfg["reference_label"]=self.names[self.cls]
        if cfg.get("fusion_preview"):
            from perception_engine import build
            self.fusion=build(self,image if cfg["mode"]=="image" else None)
            if cfg["mode"]=="image":
                cfg["reference_label"]="参考图相似区域"

    def match(self,images):
        import numpy as np
        if self.cfg.get("target"):return self.condition.match(images)
        hits=[[] for _ in images]
        if self.cfg["mode"]=="image":
            import frame_recall
            proposed=self.detector.predict([np.asarray(im)[:,:,::-1].copy() for im in images],
                imgsz=1280,conf=.14 if self.expand else .25,verbose=False,device=self.device)
            if len(proposed)!=len(images):raise ValueError("检测输出帧数不匹配")
            for i,im in enumerate(images):
                windows=frame_recall.windows(*im.size)
                base=[True]*len(windows)
                for rank,(x,y,u,v,score,k) in enumerate(proposed[i].boxes.data.cpu().tolist()[:14]):
                    standard=rank<8 and score>=.25 and min(u-x,v-y)>=20
                    if standard or (self.expand and min(u-x,v-y)>=12):
                        windows.append((int(x),int(y),int(u),int(v)))
                        base.append(standard)
                boxes=proposed[i].boxes.data.cpu().tolist()
                if self.expand:
                    from frame_reference_rank import views,rerank
                    for window in views(im,boxes):
                        if window not in windows:
                            windows.append(window)
                            base.append(False)
                import torch
                features=torch.cat([self.features([im.crop(box) for box in windows[j:j+12]]) for j in range(0,len(windows),12)])
                scores=(features@self.reference).cpu().numpy()
                checks=(features@self.text.T).cpu().numpy()
                valid=np.array(base)&(scores>=self.cfg["similarity"])
                fallback=False
                if self.expand:
                    original=valid.copy()
                    if self.original_cls is not None:
                        original &= frame_recall.evidence(checks,checks,self.original_cls)[0]>=.004
                    concepts=(features@self.concepts.T).cpu().numpy()
                    valid=frame_recall.select(scores,checks,concepts,np.array(base),self.cls,self.cfg["similarity"],True)
                    if self.cls is not None:
                        from frame_zero_shot import Intent,rank_candidate
                        k=self.cls
                        evidence=np.column_stack((checks[:,k],concepts[:,k],np.delete(checks,k,axis=1).max(1),np.delete(concepts,k,axis=1).max(1)))
                        # Detector-only grounding. No scene or VLM score is available here.
                        channel=rank_candidate(Intent((k,)),boxes,evidence,0.,0.)
                        if channel=="localized":
                            for j,window in enumerate(windows):
                                if not base[j] and any(int(b[5])==k and b[4]>=.65 and
                                    window[0]<=b[0] and window[1]<=b[1] and window[2]>=b[2] and window[3]>=b[3]
                                    for b in boxes):
                                    match=rerank([scores[j]],channel,0.,0.,minimum=self.cfg["similarity"])
                                    if match and evidence[j,:2].mean()>=evidence[j,2:].max()-.01:
                                        valid[j]=True
                    else:
                        valid |= scores>=self.cfg["similarity"]
                    if not valid.any() and original.any():
                        valid=original
                        fallback=True
                elif self.cls is not None:
                    valid &= checks[:,self.cls]-np.delete(checks,self.cls,axis=1).max(1)>=.004
                if valid.any():
                    best=int(np.argmax(np.where(valid,scores,-np.inf)))
                    hits[i].append(dict(label=self.cfg.get("reference_label","参考图相似区域"),
                        score=round(float(scores[best]),5),box=windows[best],region=best<7 or not base[best],priority=not fallback,weak_context=fallback,
                        expanded=bool(scores[best]<self.cfg["similarity"] or not base[best])))
            return hits
        results=self.detector.predict([np.asarray(im)[:,:,::-1].copy() for im in images],
            imgsz=1280,conf=.25,verbose=False,device=self.device)
        if len(results)!=len(images):raise ValueError("检测输出帧数不匹配")
        crops=[]
        for i,(im,r) in enumerate(zip(images,results)):
            w,h=im.size
            for x,y,u,v,conf,k in r.boxes.data.cpu().tolist():
                label=self.names[int(k)]
                if label not in self.cfg["labels"] or conf<self.cfg["confidence"]:continue
                if min(u-x,v-y)<16 or x<=1 or y<=1 or u>=w-1 or v>=h-1:continue
                if label=="减速带" and (v<h*.38 or u-x<v-y):continue
                pad=int(max(u-x,v-y)*.15)
                crop=im.crop((max(0,x-pad),max(0,y-pad),min(w,u+pad),min(h,v+pad)))
                import cv2
                gray=np.asarray(im.crop((x,y,u,v)).convert("L"))
                if np.std(gray)<14 or cv2.Laplacian(gray,cv2.CV_64F).var()<18:continue
                crops.append((crop,i,int(k),dict(label=label,score=round(conf,4),box=[round(n) for n in (x,y,u,v)])))
        retry={}
        for start in range(0,len(crops),12):
            batch=crops[start:start+12]
            visual=self.features([row[0] for row in batch])
            scores=(visual@self.text.T).cpu().numpy()
            concepts=(visual@self.concepts.T).cpu().numpy() if self.expand else None
            for j,((_,i,k,hit),row) in enumerate(zip(batch,scores)):
                if concepts is not None and hit["label"]=="路桩":
                    # Striped work-zone drums often win the generic bollard prompt.
                    rival=max(concepts[j,self.names.index(name)] for name in ("锥桶","防撞桶"))
                    if rival-concepts[j,k]>=.018:continue
                margin=float(row[k]-np.max(np.delete(row,k)))
                if margin>=.005:
                    hits[i].append(dict(hit,verification_margin=round(margin,5)))
                elif self.expand:
                    # Preserve detector, size and quality gates. Verify one best
                    # missed box per category with surrounding ground and neighbors.
                    if (i,k) not in retry or retry[i,k]["score"]<hit["score"]:
                        retry[i,k]=hit
        if self.expand:
            from frame_recall import supplement,verify_context
            verify_context(self,images,hits,retry)
            supplement(self,images,hits)
            if self.cfg.get("road_preview"):
                from frame_road_objects import refine
                refine(self,images,hits)
        return hits


def _read_candidate(path):
    try:
        raw,image,ext=read_image(path)
    except (ValueError,OSError,RuntimeError):
        return None
    return image,dict(path=path if isinstance(path,IndexedPath) else str(path),asset_id=getattr(path,"asset_id",None),sha256=sha(raw),ext=ext,width=image.width,height=image.height)


def prefetched(iterator, stop, workers=4, direct=False):
    """Pipeline disk reads and inference. Bound decoded frames and preserve sampling order."""
    import itertools
    import source_frames
    from concurrent.futures import ThreadPoolExecutor
    from collections import deque
    def direct_read(path,resize):
        from bump_stream import read
        result=read(path,_read_candidate,resize)
        if result and hasattr(path,"timeline"):
            result[1]["path"]=path
        return result
    with ThreadPoolExecutor(max_workers=workers) as pool, ThreadPoolExecutor(max_workers=1) as video:
        pending=deque()
        while not stop.exists():
            # Video references share a sequential decoder. Avoid parallel seeks.
            for path in itertools.islice(iterator,12-len(pending)):
                executor=video if source_frames.is_reference(path) else pool
                if direct and executor is video:
                    pending.append(executor.submit(direct_read,path,direct if isinstance(direct,list) else None))
                else:
                    pending.append(executor.submit(_read_candidate,path))
            if not pending:
                return
            batch=[pending.popleft().result() for _ in range(min(6,len(pending)))]
            if stop.exists():
                return
            yield batch


def goal_names(cfg):
    if cfg["mode"]=="image":return ["以图搜图"]
    return [cfg["target"]] if cfg.get("target") else list(dict.fromkeys(cfg["labels"]))


def validated_goals(cfg,body):
    goals=body.get("goals",{})
    if not isinstance(goals,dict):raise ValueError("各类别目标必须按名称填写")
    if not goals:return {}
    if cfg["limit"] or set(goals)!=set(goal_names(cfg)):
        raise ValueError("请为每种所选物体设置目标，按目标挖掘不能设置扫描上限")
    if any(type(n) is not int or not 1<=n<=10000000 for n in goals.values()):
        raise ValueError("每类目标须为 1 到 1000 万的整数")
    return goals


def goal_reached(goals,counts):
    return bool(goals) and all(counts[label]>=n for label,n in goals.items())


def reviewed_batches(iterator, stop, cfg, reuse):
    from contextlib import ExitStack
    with ExitStack() as stack:
        conn = None
        opts = {"direct": cfg.get("bump_resize", True)} if cfg.get("bump_stream") else {}
        for batch in prefetched(iterator, stop, **opts):
            valid = [item for item in batch if item is not None]
            if reuse and conn is None and (ROOT / "frame-tags.sqlite3").exists():
                conn = stack.enter_context(frame_tags.db(ROOT))
            known, decisions = frame_tags.batch_reviews(conn, cfg, valid)
            yield batch, valid, known, decisions


class ScanHistory:
    """Commit only consumed, readable frames after the job's results are saved."""
    def __init__(self, db, cfg, status):
        from collections import deque
        self.db=db
        self.status=status
        self.incremental=cfg.get("incremental",False)
        self.pending=deque()
        fields=("group","project","mode","target","condition","exclude","reference_sha256",
                "visual_box","confidence","similarity","per_second","stride","policy","encoder",
                "detector","perception_release","fusion_models","expand","reuse_tags",
                "lane_fork_sha256","router_sha256","paint_trial","context_preview","mask_preview")
        if cfg.get("shared_fusion"):
            fields += ("shared_fusion",)
        if cfg.get("tsr_route"):
            fields += ("tsr_route","tsr_hub","country")
        if cfg.get("bump_fusion"):
            fields += ("bump_fusion",)
        if cfg.get("bump_lock"):
            fields += ("bump_lock",)
        if cfg.get("scene_condition"):
            fields += ("scene_condition",)
        query={k:cfg.get(k) for k in fields}
        query["labels"]=sorted(cfg.get("labels") or [])
        self.key=sha(json.dumps(query,sort_keys=True).encode())
        db.execute("CREATE TABLE IF NOT EXISTS scanned (query TEXT, token BLOB, PRIMARY KEY(query,token)) WITHOUT ROWID")
        db.execute("CREATE TEMP TABLE completed (token BLOB PRIMARY KEY) WITHOUT ROWID")
        self.resuming=False
        self.inherited=cfg.get("previous_scan_key")
        status.setdefault("skipped_unchanged",0)

    def restore(self,folder):
        # Compare only with this job's checkpoint. Other projects and other
        # runs of the same query must not change full-scan coverage.
        path = folder/"resume.sqlite3"
        if not path.is_file():
            raise ValueError("未找到任务断点")
        self.db.execute("ATTACH DATABASE ? AS checkpoint",(str(path),))
        key,payload = self.db.execute("SELECT query,payload FROM checkpoint.meta").fetchone()
        if key!=self.key:
            raise ValueError("检索配置或感知版本已变化，不能混用已有候选")
        saved=json.loads(payload)
        if saved["job"]!=folder.name or saved["scanned"]!=self.status["scanned"]:
            raise ValueError("断点与任务不匹配")
        self.db.execute("CREATE TEMP TABLE prior AS SELECT token FROM checkpoint.frames")
        self.db.execute("CREATE UNIQUE INDEX prior_tokens ON prior(token)")
        self.db.execute("INSERT INTO completed SELECT token FROM prior")
        self.db.commit()
        self.db.execute("DETACH DATABASE checkpoint")
        self.resuming=True
        return saved

    def checkpoint(self,folder,recent,signatures,rows):
        # Never reuse a partially written SQLite file or its rollback journal.
        temp=folder/("resume."+uuid.uuid4().hex+".next")
        self.db.execute("ATTACH DATABASE ? AS checkpoint",(str(temp),))
        self.db.execute("DROP TABLE IF EXISTS checkpoint.frames")
        self.db.execute("DROP TABLE IF EXISTS checkpoint.meta")
        self.db.execute("CREATE TABLE checkpoint.frames AS SELECT token FROM completed")
        self.db.execute("CREATE TABLE checkpoint.meta(query TEXT,payload TEXT)")
        payload=dict(job=folder.name,scanned=self.status["scanned"],recent=recent,signatures=signatures)
        payload.update(rows=rows,config_sha=sha((folder/"config.json").read_bytes()),
                       status={k:v for k,v in self.status.items() if k!="config"})
        self.db.execute("INSERT INTO checkpoint.meta VALUES (?,?)",(self.key,json.dumps(payload,allow_nan=False)))
        self.db.commit()
        self.db.execute("DETACH DATABASE checkpoint")
        os.replace(temp,folder/"resume.sqlite3")
        self.status["checkpoint_scanned"]=self.status["scanned"]

    def filter(self, paths, stop):
        import source_frames
        for index,path in enumerate(paths):
            if index%128==0 and stop.exists():return
            # Video refs already include the recording version and frame number.
            try:
                version=""
                if not source_frames.is_reference(path):
                    st=os.stat(path)
                    version=f"{st.st_size}:{st.st_mtime_ns}"
                token=hashlib.sha256(os.fsencode(path)+b"\0"+version.encode()).digest()
            except OSError:
                token=None
            if self.resuming and token and self.db.execute(
                    "SELECT 1 FROM prior WHERE token=?",(token,)).fetchone():
                continue
            if self.inherited and token and self.db.execute(
                    "SELECT 1 FROM scanned WHERE query=? AND token=?",(self.inherited,token)).fetchone():
                continue
            if self.incremental and token and self.db.execute(
                "SELECT 1 FROM scanned WHERE query=? AND token=?",(self.key,token)).fetchone():
                self.status["skipped_unchanged"]+=1
                continue
            self.pending.append(token)
            yield path

    def consumed(self, readable):
        token=self.pending.popleft()
        if readable and token:
            self.db.execute("INSERT OR IGNORE INTO completed VALUES (?)",(token,))

    def publish(self):
        self.db.execute("INSERT OR IGNORE INTO scanned SELECT ?,token FROM completed",(self.key,))
        self.db.commit()


def recover_checkpoint(folder,status):
    """Roll back only to a committed batch, never to prefetched paths or live counters."""
    import sqlite3
    path=folder/"resume.sqlite3"
    try:
        with contextlib.closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            if db.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise ValueError("断点校验失败")
            saved=json.loads(db.execute("SELECT payload FROM meta").fetchone()[0])
        snap=saved["status"]
        rows=saved["rows"]
        if (saved["job"]!=folder.name or snap["id"]!=folder.name or
                snap["scanned"]!=saved["scanned"] or len(rows)!=snap["matched"] or
                saved["config_sha"]!=sha((folder/"config.json").read_bytes())):
            raise ValueError("任务、扫描配置或候选与断点不匹配")
    except (sqlite3.Error,KeyError,TypeError,OSError) as exc:
        raise ValueError("断点不可用，请保留已有结果并重新扫描") from exc
    dump(folder/"rows.json",rows)
    if not (folder/"approved.json").exists():dump(folder/"approved.json",[])
    return dict(snap,config=status["config"],resumable=True,state="paused",
                checkpoint_scanned=snap["scanned"],published=len(rows),
                resume_count=status.get("resume_count",0))


def screen(folder,cfg,status,worker_lock=None):
    import sqlite3
    # One-shot callers without a job id have no resumable task to attach to.
    with contextlib.ExitStack() as resources:
        db=None
        if cfg.get("group") or (cfg["mode"]=="object" and status.get("id")):
            dbfile=str(ROOT/"scan-history.sqlite3") if cfg.get("group") else ":memory:"
            db=resources.enter_context(contextlib.closing(sqlite3.connect(dbfile,timeout=30)))
        signs=None
        if cfg.get("tsr_hub"):
            from scene_adapter import frame_signs
            check_tsr(cfg,status)
            signs=resources.enter_context(frame_signs(cfg))
        return _screen(folder,cfg,status,db,worker_lock,signs)


def pause_reference(folder,status,lock,timing):
    """Retain the reference in memory only. Release the queue while waiting."""
    import fcntl
    began=time.monotonic()
    status.update(state="paused",resumable=True)
    dump(folder/"status.json",status)
    fcntl.flock(lock,fcntl.LOCK_UN)
    while (folder/"pause").exists() and not (folder/"stop").exists():
        time.sleep(.25)
    status.pop("resumable",None)
    status["state"]="queued"
    dump(folder/"status.json",status)
    while not (folder/"stop").exists():
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            break
        except BlockingIOError:
            time.sleep(.25)
    now=time.monotonic()
    delay=now-began
    status["paused_seconds"]=status.get("paused_seconds",0)+delay
    timing.start+=delay
    timing.samples.clear()
    timing.samples.append((now,status["scanned"]))
    status["state"]="running"
    dump(folder/"status.json",status)


def bump_policy(cfg):
    fields = ("policy", "fusion_preview", "road_evidence", "bump_fusion",
              "bump_stream", "bump_router", "router_sha256", "bump_resize", "bump_head_sha256",
              "inference_service", "expand", "stride", "per_second", "confidence")
    return {k: cfg.get(k) for k in fields}


def check_tsr(cfg, status):
    expected=tsr_mining.contract()
    if (cfg.get("tsr_hub")!=status["config"].get("tsr_hub")
            or cfg.get("tsr_hub")!=os.getenv("SCENE_HUB_SHA256")
            or cfg.get("tsr_route")!=expected or status["config"].get("tsr_route")!=expected
            or not tsr_mining.is_sign(cfg.get("target"))):
        raise ValueError("TSR 路由版本不一致，请保留原任务并重新创建")


def check_continuation(cfg, status):
    core.check_release(cfg.get("perception_release"))
    if cfg.get("tsr_route") or status.get("config",{}).get("tsr_route"):
        check_tsr(cfg, status)
    if "减速带" in cfg.get("labels", []):
        lock = cfg.get("bump_lock")
        if not lock or lock != bump_policy(cfg) or lock != status["config"].get("bump_lock"):
            raise ValueError("减速带算法版本缺失或已变化，请保留原任务并重新全量扫描")


def sign_batch(matcher,images,paths,cfg):
    if hasattr(matcher,"audited"):
        pairs=matcher.audited(images,paths)
    elif isinstance(matcher,tsr_mining.SignMiner):
        pairs=[]
        for image,path in zip(images,paths):
            audit=[]
            cc=tsr_mining.tsr_country.country(path,cfg.get("country",""))
            hits,=matcher.match([image],cc,audit=audit)
            pairs.append((hits,audit[0] if audit else []))
    else:
        return matcher.match_sources(images,paths),[[] for _ in images]
    if len(pairs)!=len(images):
        raise ValueError("标牌分流与帧数量不符")
    return [p[0] for p in pairs],[p[1] for p in pairs]


def stage_backs(folder,cfg,im,meta,evidence):
    if not any(h.get("decision")=="back" for h in evidence):
        return
    if meta.get("raw_video") and not meta.get("sha256"):
        import bump_stream
        meta["sha256"]=bump_stream.delivery_digest(im)
    sha=meta["sha256"]
    cc=evidence[0]["country"]
    release=cfg["tsr_route"]["country_pins"][cc]
    if (not re.fullmatch("[a-f0-9]{64}",sha) or cc not in tsr_mining.tsr_country.COUNTRIES or
            any(h.get("tsr_release")!=release or h.get("country")!=cc for h in evidence)):
        raise ValueError("背面证据与任务版本不一致")
    sub=folder/"sign-backs"/cc
    sub.mkdir(parents=True,exist_ok=True)
    dump(sub/(sha+".json"),dict(path=meta["path"],width=im.width,height=im.height,
         sha256=sha,hits=evidence,country=cc))


def finish_backs(folder,cfg,status):
    if not (folder/"sign-backs").is_dir():
        return
    if __package__:
        from .tsr_v4_backs import build_pool,publish
    else:
        from tsr_v4_backs import build_pool,publish
    pools=[]
    for sub in sorted((folder/"sign-backs").iterdir()):
        cc=sub.name
        pool=build_pool((load(f) for f in sorted(sub.glob("*.json"))),job=folder.name,
                        country=cc,release=cfg["tsr_route"]["country_pins"][cc],folder=folder)
        if pool["count"]:
            publish(pool,ROOT.parent/"clean_pools")
            pools.append({k:pool[k] for k in ("pool_id","country","frame_count","box_count")})
    status["sign_back_pools"]=pools


def sign_review_pending(row):
    hits=row.get("hits",())
    if not any(h.get("decision") in ("review","front") for h in hits):
        return False
    return (any(h.get("decision")=="review" and h.get("review") not in ("yes","no") for h in hits)
            or not any(h.get("review")!="no" and h.get("decision") in ("review","front") for h in hits))


def _screen(folder,cfg,status,db,worker_lock=None,signs=None):
    cascade=None
    if cfg.get("shared_fusion"):
        from perception_engine import shared_fusion
        from fusion_clients import frame_batch
        cascade=shared_fusion(cfg["shared_fusion"])
    import itertools
    from mining_bridge import _dhash64
    # Workers are fresh subprocesses. The dashboard may still hold an older
    # module when a deployment happens while another search is running.
    if status.get("resuming") or cfg.get("previous_job"):
        check_continuation(cfg, status)
    elif cfg.get("perception_release"):
        core.check_release(cfg["perception_release"])
    cfg["policy"]=ROAD_PREVIEW_POLICY if cfg.get("road_preview") else POLICY
    cfg["secondary_review"]=bool(cfg.get("expand") and cfg.get("condition") and cfg.get("target"))
    cfg["perception_release"]=(core.release_record("frame-clean") if cfg.get("labels")==[LANE_FORK] or cfg.get("paint_trial")
                               else core.release_record("frame-clean",core.WORLD,MODEL))
    lane=None
    if (cfg["mode"]=="object" and not cfg.get("target") and cfg.get("expand")
            and "减速带" in cfg.get("labels",[]) and not cfg.get("paint_trial")):
        cfg.update(fusion_preview=True, road_evidence=True)
    if cfg.get("tsr_route") or status.get("config",{}).get("tsr_route"):
        from perception_engine import traffic_sign_miner
        check_tsr(cfg,status)
        cfg.update(policy=tsr_mining.VERSION,detector="tsr_sign.pt",
                   perception_release=core.release_record("frame-clean",core.SIGN_MODEL,core.WORLD,core.GROUND,core.SIGLIP,core.POSE))
        matcher=signs or traffic_sign_miner(cfg)
    elif cfg.get("paint_trial"):
        from perception_engine import road_paint as RoadPaint
        definitions=paint_catalog()
        if cfg["paint_trial"]!=definitions["version"] or not set(cfg["labels"])<={r["name"] for r in definitions["items"] if r["enabled"]}:
            raise ValueError("道路标线试验配置已变更，请重新建任务")
        matcher=RoadPaint(cfg["labels"])
        cfg.update(policy=definitions["version"],detector=definitions["version"],expand=False,
                   fusion_preview=False,road_evidence=False,validation_only=True)
        cfg['fusion_models']={name:sha(Path(os.environ[name]).read_bytes()) for name in ('UE5_LANE_FORK_WEIGHTS','UE5_GND_HEADS','UE5_GND_PALETTE','UE5_GND_STYLE') if os.environ.get(name)}
    elif cfg["mode"]=="object" and not cfg.get("target") and LANE_FORK in cfg["labels"]:
        from perception_engine import lane_fork as ForkDetector
        from perception_lane_fork import VERSION
        lane=ForkDetector()
        if lane.net is None:
            raise RuntimeError("分叉检测模型未配置，无法执行")
        cfg["lane_fork_sha256"]=lane.digest
        other=[label for label in cfg["labels"] if label!=LANE_FORK]
        if other:
            model_cfg=dict(cfg,labels=other)
            matcher=Matcher(model_cfg,folder)
            cfg.update({k:v for k,v in model_cfg.items() if k!="labels"})
        else:
            matcher=None
            cfg.update(policy=VERSION,detector=VERSION,fusion_preview=False,road_evidence=False)
        cfg.setdefault("fusion_models",{})["lane_fork"]=VERSION
    else:
        matcher=Matcher(cfg,folder)
    ranking={}
    if cfg.get("fusion_preview"):
        from frame_index_rank import project_order,prioritize
        cfg["policy"]=ROAD_EVIDENCE_POLICY if cfg.get("road_evidence") else FUSION_POLICY
        if cfg.get("project"):
            ranking=project_order(cfg,matcher.fusion.queries.cpu().numpy())
    if cfg.get("context_preview"):
        cfg["policy"]="frame-screen-2.3-rc3" if cfg.get("mask_preview") else "frame-screen-2.3-rc2"
        if cfg.get("mask_preview"):
            cfg.setdefault("fusion_models",{})["mask"]="sam2.1_t"
            if cfg.get("visual_box"):
                cfg["fusion_models"]["visual_detector"]="yoloe-11s-seg"
    import bump_stream
    bump_stream.configure(cfg,matcher)
    bump_stream.bind_router(cfg)
    cfg.pop("bump_fusion", None)
    cfg.pop("bump_head_sha256", None)
    if cfg.get("road_evidence") and cfg.get("expand") and "减速带" in cfg.get("labels",[]):
        from perception_bump import VERSION
        cfg["bump_fusion"]=VERSION
        from bump_classifier import configured
        if configured() is not None:
            cfg["bump_head_sha256"]=core.manifest()["specialists"]["bump_head"]["sha256"]
    if cfg["mode"] == "object" and "减速带" in cfg.get("labels", []):
        actual = bump_policy(cfg)
        if cfg.get("bump_lock", actual) != actual:
            raise ValueError("当前减速带检测配置与原任务不一致，禁止降级续扫")
        cfg["bump_lock"] = actual
        # Recheck after the GPU queue, before opening history or consuming inputs.
        if os.getenv("UE5_BUMP_EXPECTED"):
            expected = json.loads(os.environ["UE5_BUMP_EXPECTED"])
            if load(Path(os.environ["UE5_BUMP_PIN"])) != expected:
                raise ValueError("等待期间减速带发布版本发生变化，禁止扫描")
            required = {"bump_fusion":"fusion","bump_head_sha256":"head_sha256"}
            if bump_stream.standalone(cfg):
                required.update(bump_router="router",bump_stream="stream",router_sha256="router_sha256")
            if (cfg["perception_release"]["build"]!=expected["build"]
                    or any(actual.get(k)!=expected[v] for k,v in required.items())):
                raise ValueError("工作进程实际加载的减速带版本不匹配，禁止扫描")
    examples=reviewed_features(matcher,cfg) if matcher is not None and not cfg.get("tsr_route") else None
    if cfg.get("project") and not cfg.get("per_second"):
        from mining_bridge import list_projects
        count=next((p["asset_count"] for p in list_projects()["projects"] if p["name"]==cfg["project"]),0)
        status["planned"]=(count+cfg["stride"]-1)//cfg["stride"]
    status["config"]=cfg
    dump(folder/"config.json",cfg)
    rows=[]
    recent=[]
    seen=set()
    # Each directory starts its own sampling interval, even for a short final directory.
    step=1 if cfg.get("per_second") or len(cfg.get("directories",[]))>1 else cfg["stride"]
    iterator=itertools.islice(inputs(cfg),0,None,step)
    if cfg["limit"] and not cfg.get("incremental") and not status.get("resuming"):
        iterator=itertools.islice(iterator,cfg["limit"])
    indexed=cfg.get("mode")=="object" and not cfg.get("target") and bool(cfg.get("project") or cfg.get("directory"))
    # Preserve video order for temporal routing. Batch lookup still reuses labels.
    known=frame_tags.known(ROOT,cfg) if indexed and cfg.get("reuse_tags",True) and not cfg.get("bump_fusion") else {}
    if known:
        from frame_index_rank import prioritize
        for path,_ in known:ranking[path]=-1
    if ranking:iterator=prioritize(iterator,ranking)
    if (cfg.get("context_preview") and cfg.get("target") and cfg.get("project")
            and cfg.get("condition") and cfg.get("goals")):
        from frame_index_rank import condition_queries, prioritize_conditions
        root = Path("/opt/ad_mining/index_store").resolve()
        file = (root / cfg["project"] / "index.faiss").resolve()
        if file.parent.parent == root:
            iterator = prioritize_conditions(iterator, file, condition_queries(matcher.condition), status)
    history=ScanHistory(db,cfg,status) if db is not None else None
    if history:
        iterator=history.filter(iterator,folder/"stop")
        if (cfg.get("incremental") or status.get("resuming")) and cfg["limit"]:
            iterator=itertools.islice(iterator,max(0,cfg["limit"]-status["scanned"]))
    started=time.monotonic()
    from screen_timing import ScanTiming
    resume=status.pop("resuming",False)
    timing=ScanTiming(started,status if resume else None)
    goals=cfg.get("goals",{})
    counts=status["candidate_counts"]=dict.fromkeys(goal_names(cfg),0)
    single=cfg["mode"]=="image" or bool(cfg.get("target"))
    signatures={name:[] for name in goals}
    if resume:
        saved=history.restore(folder)
        rows=load(folder/"rows.json")
        if len(rows)!=status["matched"]:
            raise ValueError("断点候选数不一致")
        seen={row["sha256"] for row in rows}
        recent=saved["recent"]
        signatures=saved["signatures"]
        for row in rows:
            if row.get("review_only"):
                continue
            for label in (counts if single else {h["label"] for h in row["hits"]}):
                counts[label]+=1
    published=len(rows)
    last_update=started
    durable=history is not None and cfg["mode"]=="object" and status.get("id")==folder.name
    if durable and not resume:
        history.checkpoint(folder,recent,signatures,rows)
    last_save=started
    reuse = indexed and cfg.get("reuse_tags", True)
    for batch, valid, cached, reviews in reviewed_batches(iterator, folder/"stop", cfg, reuse):
        missing = [set(cfg.get("labels") or []) - {k[0] for k in prior} for prior in cached]
        pending = [item for item, prior, need in zip(valid, cached, missing) if not prior or need]
        images=[item[0] for item in pending]
        matches=[]
        backs=None
        if images:
            if cfg.get("fusion_preview"):
                ranked=[item[1]["path"] in ranking for item in pending]
                matches=matcher.fusion.schedule(images,ranked)
                status["schedule_stats"]=dict(matcher.fusion.stats)
            else:
                if cfg.get("tsr_route") and cfg["tsr_route"].get("country_release"):
                    matches,evidence=sign_batch(matcher,images,[meta["path"] for _,meta in pending],cfg)
                    backs=iter(evidence)
                    for group in matches:
                        for hit in group:
                            hit["label"]=hit.get("fine_code",cfg["target"])
                else:
                    matches=matcher.match(images) if matcher is not None else [[] for _ in images]
                if cfg.get("paint_trial"):
                    matches=[[h for h in row if h["score"]>=cfg["confidence"]] for row in matches]
            apply_feedback(matcher,examples,images,matches)
            if cfg.get("context_preview") and cfg["mode"]=="image" and cfg.get("project"):
                from frame_context import rerank
                rerank(matcher, [meta for _, meta in pending], matches, status)
            if cfg.get("road_evidence"):
                from perception_engine import verify_road as verify
                verify(matcher,images,[item[1] for item in pending],matches)
            elif matcher is not None and not cfg.get("tsr_route"):
                from road_feedback import refine
                refine(matcher,images,[item[1] for item in pending],matches)
            if lane:
                fork_hits=[lane.match(im,meta["path"]) for im,meta in pending]
                if len(fork_hits)!=len(images):raise ValueError("分叉结果数量不一致")
                for proposals,hits in zip(fork_hits,matches):
                    hits.extend(h for h in proposals if h["score"]>=cfg["confidence"])
            if len(matches)!=len(images):raise ValueError("检索结果与图片数量不一致")
            if cascade is not None:
                frame_batch(cascade,cfg,matcher,pending,matches,folder,status)
        if reuse:
            fresh = iter(matches)
            matches = []
            for prior, need, votes in zip(cached, missing, reviews):
                hits = next(fresh) if not prior or need else []
                novel = [h for h in hits if h["label"] in need]
                kept = [h for h in novel if not frame_tags.rejected(h, votes)]
                status["rejected_repeat"] = status.get("rejected_repeat", 0) + len(novel) - len(kept)
                matches.append(list(prior.values()) + kept)
                if prior:
                    status["reused"] = status.get("reused", 0) + 1
                if prior and not need:
                    status["inference_skipped"] = status.get("inference_skipped", 0) + 1
        if cfg.get("scene_condition") and any(matches):
            from perception_engine import verify_scene
            if not hasattr(matcher,"scene_verifier"):
                from perception_engine import verifier
                matcher.scene_verifier=verifier()
            verify_scene([item[0] for item in valid],matches,cfg["scene_condition"],matcher.scene_verifier)
        results=iter(matches)
        for item in batch:
            if history:history.consumed(item is not None)
            status["scanned"]+=1
            if item is None:
                status["unreadable"]+=1
                continue
            im,meta=item
            hits=next(results)
            if backs is not None:
                stage_backs(folder,cfg,im,meta,next(backs))
            if not hits:continue
            review_only=all(h.get("decision")=="review" for h in hits)
            labels=sorted(set(x["label"] for x in hits))
            if goals and not single:
                hits=[h for h in hits if counts[h["label"]]<goals[h["label"]]]
                if not hits:continue
            if meta.get("raw_video") and not meta.get("sha256"):
                meta["sha256"]=bump_stream.delivery_digest(im)
            signature=_dhash64(im)
            if goals:
                def distinct(label):
                    return all(bin(signature^val).count("1")>3 for val in signatures[label])
                if single:
                    if not distinct(next(iter(goals))):hits=[]
                else:
                    unique={label for label in {h["label"] for h in hits} if distinct(label)}
                    hits=[h for h in hits if h["label"] in unique]
            if not hits or meta["sha256"] in seen or (not goals and any(labels==old and bin(signature^val).count("1")<=3 for old,val in recent)):
                status["duplicates"]+=1
                continue
            if not review_only:
                recent=(recent+[(labels,signature)])[-20:]
            seen.add(meta["sha256"])
            for label in (() if review_only else counts.keys() if single else {h["label"] for h in hits}):
                counts[label]+=1
                if goals:signatures[label].append(signature)
            rows.append(dict(meta,hits=hits,**({"review_only":True} if review_only else {}),score=hits[0]["score"] if cfg.get("target") else max(x["score"] for x in hits),
                             **({"rank_score":hits[0]["rank_score"]} if "rank_score" in hits[0] else {})))
            if goal_reached(goals,counts):break
        timing.update(status,time.monotonic())
        status["matched"]=len(rows)
        if goal_reached(goals,counts):break
        now=time.monotonic()
        publish=len(rows)>published and (not published or now-last_update>=60)
        if durable and (publish or last_save==started or now-last_save>=60):
            history.checkpoint(folder,recent,signatures,rows)
            last_save=now
        if publish:
            dump(folder/"rows.json",rows)
            if not published and not (folder/"approved.json").exists():dump(folder/"approved.json",[])
            published=status["published"]=len(rows)
            last_update=time.monotonic()
        dump(folder/"status.json",status)
        if worker_lock is not None and cfg["mode"]=="image" and (folder/"pause").exists():
            pause_reference(folder,status,worker_lock,timing)
    stopped=(folder/"stop").exists()
    if stopped and not rows and (not history or cfg["mode"]!="object"):raise InterruptedError()
    status["finish_reason"]=("goal" if goal_reached(goals,counts) else "stopped" if stopped else
                             "limit" if cfg["limit"] and status["scanned"]>=cfg["limit"] else "exhausted")
    status["published"]=len(rows)
    if not status["scanned"] and status.get("skipped_unchanged"):
        status["finish_reason"]="unchanged"
    elif not stopped and status["scanned"]<=status["unreadable"]:raise ValueError("没有可读取的源图片")
    rows.sort(key=candidate_score, reverse=True)
    if cfg.get("target"):
        status["priority"]=sum(bool(r["hits"][0]["priority"]) for r in rows)
    dump(folder/"rows.json",rows)
    if not (folder/"approved.json").exists():dump(folder/"approved.json",[])
    if not stopped and cfg.get("tsr_route"):
        finish_backs(folder,cfg,status)
    if indexed and rows:frame_tags.ingest(ROOT,folder.name,cfg,rows)
    if history:
        history.publish()
        if status["finish_reason"]=="stopped" and cfg["mode"]=="object":
            history.checkpoint(folder,recent,signatures,rows)
            status["resumable"]=True
        elif durable or resume:
            status.pop("checkpoint_scanned",None)
    status["state"]="review" if rows else "stopped" if stopped else "empty"
    if status.get("resumable") and (folder/"pause").exists():
        status["state"]="paused"
    if durable and not status.get("resumable"):
        # The final state must be durable before retiring the recovery point.
        dump(folder/"status.json",status)
        (folder/"resume.sqlite3").unlink(missing_ok=True)


def approved_rows(folder):
    approved=set(load(folder/"approved.json"))
    rows=[r for r in load(folder/"rows.json") if r["sha256"] in approved]
    if not rows or len(rows)!=len(approved):raise ValueError("请先确认候选帧")
    return rows


def verified_source(row):
    import source_frames
    data=source_frames.read_bytes(row["path"])
    if sha(data)!=row["sha256"]:raise ValueError("源帧已变化，停止交付")
    return data


def package(folder,cfg,status):
    if cfg.get('paint_trial'):raise ValueError("标线试验候选仅供复核，未通过验收")
    rows=approved_rows(folder)
    for row in rows:verified_source(row)
    status.update(state="ready",delivered=len(rows))


def stream_package(folder,output):
    cfg=load(folder/"config.json")
    rows=approved_rows(folder)
    frame_tags.decorate(ROOT,folder.name,cfg,rows)
    for row in rows:
        if sign_review_pending(row):
            raise ValueError("请先逐框复核待定标牌")
        if "hits" in row:row["hits"]=[h for h in row["hits"] if h.get("review")!="no" and h.get("tag_state")!="rejected"]
    archive=zipfile.ZipFile(output,"w",allowZip64=True)
    try:
        for i,row in enumerate(rows):
            data=verified_source(row)
            row["file"]="frames/%06d_%s.%s"%(i+1,row["sha256"][:12],row["ext"])
            archive.writestr(row["file"],data)
        archive.writestr("manifest.json",json.dumps(dict(job=folder.name,policy=cfg["policy"],source=cfg,
            human_confirmed=True,annotation_ground_truth=False,frames=rows),ensure_ascii=False,indent=2).encode())
    except Exception:
        # A partial stream must never look like a complete ZIP.
        archive.fp=None
        raise
    archive.close()


def worker(key,action):
    import fcntl
    folder=job(key)
    state=folder/"status.json"
    for _ in range(200):
        if state.exists() and load(state).get("pid")==os.getpid():break
        time.sleep(.05)
    else:raise RuntimeError("任务状态未就绪")
    s=load(state)
    try:
        cfg=load(folder/"config.json")
        if action=="export":
            package(folder,cfg,s)
        else:
            with open("/data/render_hybrid/.objtask.lock","a") as lock:
                while True:
                    if (folder/"stop").exists():raise InterruptedError()
                    try:fcntl.flock(lock,(fcntl.LOCK_SH if os.getenv("ADLOOP_MINING_SLOT") else fcntl.LOCK_EX)|fcntl.LOCK_NB);break
                    except BlockingIOError:time.sleep(1)
                start=time.monotonic()
                s.update(state="running",started_at=time.time())
                previous=s.get("elapsed_seconds",0)
                s["queue_seconds"]=round(s.get("queue_seconds",0)+max(0,s["started_at"]-s.get("queued_at",s["created"])),2)
                dump(state,s)
                try:
                    from bump_stream import enable_installed_router
                    enable_installed_router(cfg)
                    screen(folder,cfg,s,lock)
                finally:
                    s["elapsed_seconds"]=round(previous+time.monotonic()-start-s.get("paused_seconds",0),2)
                    s["finished_at"]=time.time()
    except InterruptedError:
        s.update(state="stopped")
        if s.get("resuming") and (folder/"resume.sqlite3").is_file():
            s.update(resumable=True,finish_reason="stopped")
    except Exception as exc:
        import traceback
        traceback.print_exc()
        s.update(state="failed",error=str(exc)[:220])
    dump(state,s)


def projects():
    path=ROOT/"projects.json"
    return load(path) if path.exists() else {}


def directory_list(body):
    values=body.get("directories")
    if values is None:values=[body.get("directory") or ""]
    if not isinstance(values,list) or not all(isinstance(v,str) for v in values):
        raise ValueError("目录格式不正确，请每行填写一个路径")
    return list(dict.fromkeys(v.strip() for v in values if v.strip()))


def directory_roots(body):
    roots=[]
    for i,value in enumerate(directory_list(body),1):
        if not value.isprintable():raise ValueError("请每行填写一个目录")
        try:root=source_dir(value)
        except (OSError,ValueError) as exc:raise ValueError(f"第 {i} 个目录不可用：{value}") from exc
        if root in roots:raise ValueError(f"第 {i} 个路径指向重复目录")
        if any(root in other.parents or other in root.parents for other in roots):
            raise ValueError(f"第 {i} 个目录和其他目录有包含关系，请勿重复扫描")
        roots.append(root)
    return roots


def create_project(body):
    import fcntl
    editing=body.get("action")=="update_project"
    from screen_project_removal import preview,remove,source_key
    deleting=body.get("action") in ("delete_project","preview_delete_project")
    name=str(body.get("name") or "").strip()
    directories=directory_list(body)
    project=str(body.get("project") or "").strip()
    if not deleting:
        if not name or len(name)>80 or not name.isprintable():raise ValueError("请输入有效的项目名称")
        if bool(directories)==bool(project):raise ValueError("请选择一个数据来源")
        if directories:directory_roots(body)
        elif next(inputs(dict(project=project)),None) is None:raise ValueError("仓库项目无图片")
    ROOT.mkdir(parents=True,exist_ok=True)
    with (ROOT/"projects.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        data=projects()
        key=body.get("group") if editing or deleting else uuid.uuid4().hex
        if editing or deleting:
            if key=="legacy" or key not in data or data[key].get("deleted"):
                raise ValueError("该项目不存在或不可修改")
        if deleting:
            if body["action"]=="preview_delete_project":return preview(ROOT,data[key])
            return remove(ROOT,data,key,body.get("confirmation"),dump)
        if any(k!=key and not p.get("deleted") and p["name"].casefold()==name.casefold() for k,p in data.items()):raise ValueError("已存在同名项目")
        item=dict(id=key,name=name,directory=directories[0] if directories else "",directories=directories,project=project)
        if not editing:
            # Scan-history and multi-root frame tags use the project id in their keys.
            previous=next((k for k,v in reversed(list(data.items())) if v.get("deleted")
                           and v.get("cache_source")==source_key(item)),None)
            if previous:item.update(id=previous,generation=uuid.uuid4().hex)
        data[item["id"]]=item
        dump(ROOT/"projects.json",data)
        return item


def visual_enabled():
    return os.getenv("FRAME_PROMPT_PREVIEW")=="1" and os.getenv("FRAME_CONTEXT_PREVIEW")=="1"


def create(body):
    from perception_engine import SCENES
    # Named object searches with scene-only conditions should use the same
    # specialist as the category picker, including on frames with reused tags.
    scene = ""
    labels = body.get("labels")
    if (body.get("mode")=="object" and not body.get("target") and isinstance(labels,list)
            and len(labels)==1 and tsr_mining.is_sign(labels[0])):
        body=dict(body,target=labels[0])
    if (body.get("mode")=="object" and str(body.get("target","")).strip()=="减速带"
            and not body.get("exclude") and (not body.get("condition") or body.get("condition") in SCENES)):
        scene=body.get("condition") or ""
        body=dict(body,target="",labels=["减速带"],expand=True)
    group=projects().get(body.get("group"))
    if body.get("group") and (not group or group.get("deleted")):raise ValueError("找不到清洗项目")
    if group:body=dict(body,project=group["project"],directory=group["directory"],directories=directory_list(group))
    from PIL import Image
    mode=body.get("mode")
    if mode not in ("object","image"):raise ValueError("请选择检索模式")
    project=str(body.get("project") or "").strip()
    directories=directory_list(body)
    directory=directories[0] if directories else ""
    if bool(project)==bool(directory):raise ValueError("请选择项目或指定一个源数据路径")
    cfg=dict(group=group["id"] if group else "",group_name=group["name"] if group else "",mode=mode,project=project,directory=directory,policy=POLICY,
             labels=body.get("labels") or [],limit=int(body.get("limit",0)),
             stride=int(body.get("stride",1)),confidence=float(body.get("confidence",.35)),
             similarity=float(body.get("similarity",.78)),encoder=MODEL)
    name=str(body.get("task_name") or "").strip()
    if len(name)>80 or (name and not name.isprintable()):raise ValueError("任务名称不合法")
    cfg["per_second"]=body.get("per_second","stride" not in body) is True
    if cfg["per_second"]:cfg["stride"]=10
    cfg["task_name"]=name
    if scene:
        cfg["scene_condition"]=scene
        cfg["task_name"]=name or scene+" · 减速带"
    cfg["reuse_tags"]=body.get("reuse_tags",True) is True
    cfg["expand"]=body.get("expand") is True
    if (os.environ.get("FRAME_FUSION_PREVIEW")=="1" and not body.get("target")
            and (mode=="image" or cfg["expand"])):
        cfg["fusion_preview"]=True
        cfg["policy"]=FUSION_POLICY
        if (os.getenv("FRAME_ROAD_EVIDENCE_PREVIEW")=="1" and mode=="object"
                and isinstance(cfg["labels"],list) and any(k in cfg["labels"] for k in ("三角警示牌","减速带"))):
            cfg["road_evidence"]=True
            cfg["policy"]=ROAD_EVIDENCE_POLICY
    if not (0<=cfg["limit"]<=10000000 and 1<=cfg["stride"]<=1000 and
            .25<=cfg["confidence"]<=.95 and .5<=cfg["similarity"]<=1):
        raise ValueError("检索参数超出范围")
    cfg["incremental"]=bool(group) and body.get("incremental") is True
    if directory:
        roots=directory_roots(body)
        cfg.update(directories=directories,source_root=str(roots[0]),source_roots=list(map(str,roots)))
    if mode=="object" and body.get("target"):
        for key in ("target","condition","exclude"):
            text=str(body.get(key) or "").strip()
            if len(text)>100 or (text and (not text.isprintable() or "<" in text or ">" in text)):
                raise ValueError("目标和条件请使用简短的可见特征描述")
            cfg[key]=text
        if not cfg["target"]:raise ValueError("请输入目标")
        cfg["labels"]=[cfg["target"]+" "+cfg["condition"]]
    elif mode=="object":
        if not cfg["labels"] or not isinstance(cfg["labels"],list) or any(not isinstance(k,str) for k in cfg["labels"]):
            raise ValueError("请选择目标物体")
        cfg["detector"]="yolov8l-worldv2.pt"
        if any(k not in LABELS and k!=LANE_FORK for k in cfg["labels"]):
            definitions=paint_catalog()
            if not set(cfg["labels"])<={r["name"] for r in definitions["items"] if r["enabled"]}:
                raise ValueError("标线试验请单独创建任务，且仅可选择已启用的类别")
            cfg.update(paint_trial=definitions["version"],policy=definitions["version"],
                       detector=definitions["version"],expand=False,validation_only=True,
                       fusion_preview=False,road_evidence=False,reuse_tags=False)
        if LANE_FORK in cfg["labels"] and not os.environ.get("UE5_LANE_FORK_WEIGHTS"):
            raise ValueError("分叉检测模型尚未发布")
        if set(cfg["labels"])=={LANE_FORK}:
            from perception_lane_fork import VERSION
            cfg.update(detector=VERSION,policy=VERSION,expand=False,fusion_preview=False)
    else:
        raw=base64.b64decode(body["reference"],validate=True)
        if len(raw)>5*1024**2:raise ValueError("参考图不能超过 5 MB")
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ("JPEG","PNG","WEBP") or not 32<=min(im.size) or im.width*im.height>24000000:
                raise ValueError("请上传有效的 JPG、PNG、WebP 参考图")
            image=im.convert("RGB")
            if body.get("reference_region") is not None:
                from perception_engine import source_box
                box=source_box(body["reference_region"],image.size)
                if visual_enabled() and cfg.get("fusion_preview") and max(image.size)<=1600:
                    cfg["visual_box"]=box
                else:
                    image=image.crop(box)
            if not cfg.get("visual_box"):
                image.thumbnail((1024,1024))
    if os.getenv("FRAME_CONTEXT_PREVIEW")=="1" and (cfg.get("fusion_preview") or (cfg.get("target") and cfg["expand"])):
        cfg["context_preview"]=True
        if visual_enabled() and (cfg.get("target") or cfg.get("visual_box")):
            cfg["mask_preview"]=True
    if mode=="object" and tsr_mining.is_sign(cfg.get("target")):
        if body.get("country"):
            cfg["country"]=tsr_mining.tsr_country.country(explicit=body["country"])
        cfg.update(tsr_route=tsr_mining.contract(),tsr_hub=os.getenv("SCENE_HUB_SHA256"),
                   policy=tsr_mining.VERSION,detector="tsr_sign.pt",
                   expand=body.get("expand",True) is True,fusion_preview=False,road_evidence=False,
                   context_preview=False,mask_preview=False)
    if cfg.get("tsr_route",{}).get("country_release"):
        cfg["labels"]=list(tsr_mining.tsr_country.active_release().classes)
    cfg["goals"]=validated_goals(cfg,body)
    profile=None
    if os.getenv("PERCEPTION_FUSION_MODE","off")!="off":
        from perception_fusion import contract as fusion_contract
        profile=fusion_contract()
    if profile and not (cfg.get("tsr_route") or cfg.get("paint_trial")
                        or (mode=="object" and not cfg.get("target") and
                            set(cfg.get("labels") or [])<={"减速带",LANE_FORK})):
        cfg["shared_fusion"]=profile
    d=job(uuid.uuid4().hex)
    d.mkdir(parents=True,mode=0o700)
    if mode=="image":
        buf=io.BytesIO()
        image.save(buf,format="JPEG",quality=95)
        cfg["reference_sha256"]=sha(buf.getvalue())
    dump(d/"config.json",cfg)
    state=dict(id=d.name,created=time.time(),state="queued",scanned=0,matched=0,unreadable=0,
               duplicates=0,config=cfg)
    if mode=="image":
        with os.fdopen(os.memfd_create("frame-reference"),"w+b") as ref:
            ref.write(buf.getvalue())
            ref.seek(0)
            start(d,state,"search",ref)
    else:start(d,state,"search")
    return state


def start(d,state,action,reference=subprocess.DEVNULL):
    state.pop("error",None)
    with (d/"worker.log").open("ab") as log:
        p=subprocess.Popen([PYTHON,os.path.abspath(__file__),d.name,action],cwd=str(d),
            stdin=reference,stdout=log,stderr=log,start_new_session=True,
            env=dict(os.environ,AD_VIN_DISK_CACHE="0",HF_HUB_OFFLINE="1",TOKENIZERS_PARALLELISM="false"))
        state["pid"]=p.pid
        dump(d/"status.json",state)


def can_continue_legacy(s):
    cfg=s["config"]
    return bool(s.get("finish_reason")=="stopped" and s["state"] in ("review","stopped")
                and not s.get("resumable") and not s.get("continuation") and s["scanned"]
                and cfg.get("group") and cfg.get("mode")=="object" and not cfg.get("incremental")
                and not cfg.get("limit") and not cfg.get("goals") and not cfg.get("paint_trial")
                and not cfg.get("previous_scan_key") and (ROOT/"scan-history.sqlite3").is_file())


def legacy_key(d,s):
    """Only migrate a complete history, never skip an estimated frame count."""
    import sqlite3
    cfg=load(d/"config.json")
    with contextlib.closing(sqlite3.connect(":memory:")) as tmp:
        key=ScanHistory(tmp,cfg,{}).key
    with contextlib.closing(sqlite3.connect((ROOT/"scan-history.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        count=db.execute("SELECT count(*) FROM scanned WHERE query=?",(key,)).fetchone()[0]
    if count!=s["scanned"]-s["unreadable"] or count<=0:
        raise ValueError("历史扫描记录不完整或已合并，无法安全跳过已扫描帧")
    return key


def continue_remaining(d,s):
    if not can_continue_legacy(s):
        raise ValueError("旧任务已续扫或没有可验证的扫描记录")
    cfg=load(d/"config.json")
    check_continuation(cfg,s)
    key=legacy_key(d,s)
    cfg.pop("feedback_counts",None)
    cfg.update(previous_job=d.name,previous_scan_key=key,previous_scanned=s["scanned"],
               task_name="续扫 · "+(cfg.get("task_name") or "、".join(cfg["labels"])))
    folder=job(uuid.uuid4().hex)
    folder.mkdir(mode=0o700)
    dump(folder/"config.json",cfg)
    state=dict(id=folder.name,created=time.time(),state="queued",scanned=0,matched=0,unreadable=0,
               duplicates=0,config=cfg)
    start(folder,state,"search")
    s.pop("legacy_resume",None)
    s["continuation"]=folder.name
    dump(d/"status.json",s)
    return state


def status(d):
    s=load(d/"status.json")
    if s["state"] in ("queued","running","packing") or (s["state"]=="paused" and s["config"]["mode"]=="image"):
        try:live=d.name.encode() in Path("/proc/%d/cmdline"%s["pid"]).read_bytes()
        except OSError:live=False
        if not live:
            s=load(d/"status.json")
            if s["state"] in ("queued","running","packing") or (s["state"]=="paused" and s["config"]["mode"]=="image"):
                s.update(state="failed",error="进程已中断，请重新筛选或重试打包")
    if s["state"] in ("running","queued") and ((d/"stop").exists() or (d/"pause").exists()):
        s["stopping"]=True
    if s["state"]=="failed" and s["config"]["mode"]=="object" and (d/"resume.sqlite3").is_file():
        s.update(resumable=True,legacy_resume=False)
        return s
    s["legacy_resume"]=can_continue_legacy(s)
    return s


def candidate_score(row):
    # Stable for ties, including historical rows without a score.
    return row.get("score", 0)


def detail(d,page,label=""):
    s=status(d)
    if (d/"approved.json").exists():
        items=load(d/"rows.json")
        approved=set(load(d/"approved.json"))
        excluded=set(load(d/"excluded.json")) if (d/"excluded.json").exists() else set()
        counts=dict.fromkeys(s["config"].get("labels") or [],0)
        filtered=[]
        for row in items:
            labels={hit["label"] for hit in row["hits"]}
            if len(labels)>1:
                labels.difference_update(("Other","OTHER"))
            for name in labels:
                counts[name]=counts.get(name,0)+1
            if not label or label in labels:filtered.append(row)
        if label and label not in counts:raise ValueError("无效的目标类别")
        items=sorted(filtered,key=candidate_score,reverse=True)
        s.update(label_counts=counts,filtered=len(items),filter_label=label)
        start_at=(max(1,int(page))-1)*15
        s["previous_image"]=items[start_at-1]["sha256"] if 0<start_at<=len(items) else None
        s["next_images"]=[r["sha256"] for r in items[start_at+15:start_at+30]]
        s.update(confirmed=len(approved),excluded=len(excluded),rows=[
            dict(r,decision=("yes" if r["sha256"] in approved else "no" if r["sha256"] in excluded else ""))
            for r in items[start_at:start_at+15]])
        frame_tags.decorate(ROOT,d.name,s["config"],s["rows"])
        from perception_feedback import decisions
        votes={}
        for item in decisions(ROOT,d.name):
            votes.setdefault(item["sha"],{})[item["label"]]=dict(
                answer=item["answer"],revision=item["revision"])
        for row in s["rows"]:
            row["learning"]=votes.get(row["sha256"],{})
        from model_feedback import visible
        annotations=visible(ROOT,d.name,"box")
        for row in s["rows"]:
            row["box_feedback"]=annotations.get(row["sha256"],{})
    return s


def command(body):
    import fcntl
    action=body.get("action")
    if action in ("new_project","update_project","delete_project","preview_delete_project"):return create_project(body)
    if action=="search":return create(body)
    d=job(body.get("id"))
    with (d/"review.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        s=status(d)
        if action=="continue_remaining":
            return continue_remaining(d,s)
        if s["state"]=="paused" and s["config"]["mode"]=="image" and action in ("resume","stop"):
            if action=="stop":(d/"stop").touch()
            (d/"pause").unlink(missing_ok=True)
            return dict(s,state="queued",resumable=False)
        if action=="resume":
            if s["state"]=="failed" and s.get("resumable"):
                check_continuation(load(d/"config.json"),s)
                s=recover_checkpoint(d,s)
            if s["state"] not in ("paused","review","stopped") or not s.get("resumable"):
                raise ValueError("此任务没有可用的断点，或已在运行")
            if not (d/"resume.sqlite3").is_file():
                raise ValueError("找不到断点文件")
            cfg=load(d/"config.json")
            check_continuation(cfg,s)
            if cfg["mode"]!="object" or len(load(d/"rows.json"))!=s["matched"]:
                raise ValueError("任务候选与断点不一致")
            resumed=dict(s,state="queued",resuming=True,queued_at=time.time(),
                         resume_count=s.get("resume_count",0)+1)
            for key in ("finished_at","finish_reason","resumable","stopping","recent_fps"):
                resumed.pop(key,None)
            (d/"stop").unlink(missing_ok=True)
            (d/"pause").unlink(missing_ok=True)
            start(d,resumed,"search")
            return resumed
        if action=="stop" and s["state"]=="paused":
            s.update(state="review" if s["matched"] else "stopped")
            (d/"pause").unlink(missing_ok=True)
            dump(d/"status.json",s)
            return s
        if action=="pause":
            if s["state"]!="running" or s.get("stopping"):
                raise ValueError("当前任务不能暂停")
            (d/"pause").touch()
            if s["config"]["mode"]=="image":return dict(s,stopping=True)
        if action in ("stop","pause") and s["state"] in ("queued","running"):
            (d/"stop").touch()
            s["stopping"]=True
            return s
        if action=="export_sim_pool":
            from tsr_frame_pool import export
            return dict(id=d.name,sim_pool=export(d,s,body,Path("/data/avsynth/state/clean_pools")))
        if s["state"] not in ("review","failed") or not (d/"approved.json").exists():
            raise ValueError("当前任务不可修改")
        if s.get("config",{}).get("paint_trial") and action not in ("tag_frame","tag_hit"):
            raise ValueError("标线试验仅支持逐目标复核")
        approved=set(load(d/"approved.json"))
        if action=="export":
            if not approved:raise ValueError("请先确认原图")
            s.update(state="packing")
            start(d,s,"export")
            return s
        page=body.get("page",1)
        label=body.get("filter_label","")
        if action=="learn_boxes":
            from model_feedback import boxes, BOX_LABELS
            cfg=s["config"]
            allowed=set(cfg.get("labels",[]))|set(LABELS)|set(BOX_LABELS)
            if cfg.get("target"):
                allowed.add(cfg["target"])
            if cfg["mode"]!="object" or cfg.get("validation_only") or body.get("label") not in allowed:
                raise ValueError("该任务或类别不接受框标注")
            row=next((r for r in load(d/"rows.json") if r["sha256"]==body["sha256"]),None)
            if not row:
                raise ValueError("候选帧已变化")
            if body.get("decision")!="withdraw":
                verified_source(row)
            boxes(ROOT,d.name,row,body)
            return detail(d,page,label)
        if action=="learn_frame":
            from perception_feedback import record
            cfg=s["config"]
            target=body.get("label")
            if (cfg.get("mode")!="object" or cfg.get("validation_only") or cfg.get("target")
                    or target not in cfg["labels"]):
                raise ValueError("仅支持已选物体的整帧标注")
            row=next((r for r in load(d/"rows.json") if r["sha256"]==body["sha256"]),None)
            if row is None:raise ValueError("无效候选")
            verified_source(row)
            record(ROOT,d.name,row,target,body["decision"],body.get("revision"),body.get("reason",""))
            return detail(d,page,label)
        if action in ("tag_hit","tag_frame"):
            row=next((r for r in load(d/"rows.json") if r["sha256"]==body["sha256"]),None)
            if not row:raise ValueError("无效候选")
            verified_source(row)
            frame_tags.review(ROOT,d.name,s["config"],row,body)
            if row["sha256"] in approved and any(h.get("decision") for h in row["hits"]):
                approved.discard(row["sha256"])
                dump(d/"approved.json",sorted(approved))
            return detail(d,page,label)
        if action=="reclassify_hit":
            if s["state"] not in ("review","stopped","paused") or s.get("resumable"):
                raise ValueError("请在检索完成后改类，避免覆盖扫描断点")
            rows=load(d/"rows.json")
            key=body.get("sha256","")
            hit_idx=int(body.get("hit_index",-1))
            new_label=str(body.get("new_label") or "").strip()
            allowed_labels=set(s["config"].get("labels") or [])
            if not new_label or new_label not in allowed_labels:
                raise ValueError("无效的目标类别")
            row=next((r for r in rows if r["sha256"]==key),None)
            if not row or hit_idx<0 or hit_idx>=len(row.get("hits") or []):
                raise ValueError("无效检测框")
            h=row["hits"][hit_idx]
            if h.get("tsr_release") and h["tsr_release"]!=s["config"]["tsr_route"].get(
                    "country_pins",{}).get(h.get("country"),s["config"]["tsr_route"]["country_release"]):
                raise ValueError("标牌版本已改变")
            if body.get("previous_label",h["label"])!=h["label"]:
                raise ValueError("标注已更新，请刷新")
            if h["label"]!=new_label:
                h.setdefault("prediction",{k:h[k] for k in ("label","score","tsr_class","fine_code","fine_score","fine_id","source") if k in h})
                h.setdefault("corrections",[]).append(dict(previous=h["label"],label=new_label,time=time.time()))
                h.update(label=new_label,manual_label=new_label,manual_reclassified=True)
            # Preserve original score, machine classes, detection order and box indices.
            dump(d/"rows.json",rows)
            counts=dict.fromkeys(s["config"].get("labels") or [],0)
            for r in rows:
                hl={x["label"] for x in r["hits"]}
                if len(hl)>1:hl.difference_update(("Other","OTHER"))
                for nm in hl:counts[nm]=counts.get(nm,0)+1
            s["candidate_counts"]=counts
            s["label_counts"]={k:v for k,v in counts.items() if v>0}
            dump(d/"status.json",s)
            return detail(d,page,label)
        if action=="approve_page":
            current=detail(d,page,label)
            keys=[r["sha256"] for r in current["rows"] if not r["decision"] and not sign_review_pending(r)]
            if not keys or body.get("pending")!=keys:
                raise ValueError("本页复核状态已变化，请刷新后重试")
            dump(d/"approved.json",sorted(approved.union(keys)))
            return detail(d,page,label)
        if action!="review":raise ValueError("无效操作")
        key=body["sha256"]
        if key not in {r["sha256"] for r in load(d/"rows.json")}:raise ValueError("无效候选")
        excluded=set(load(d/"excluded.json")) if (d/"excluded.json").exists() else set()
        approved.discard(key);excluded.discard(key)
        if body["decision"]=="yes":
            if s["config"].get("tsr_route"):
                row=next(r for r in load(d/"rows.json") if r["sha256"]==key)
                frame_tags.decorate(ROOT,d.name,s["config"],[row])
                if sign_review_pending(row):raise ValueError("请逐框确认或驳回待定标牌，至少保留一个正牌")
            approved.add(key)
        elif body["decision"]=="no":excluded.add(key)
        elif body["decision"]!="":raise ValueError("无效复核状态")
        dump(d/"approved.json",sorted(approved))
        dump(d/"excluded.json",sorted(excluded))
        return detail(d,page,label)


_sizes = {}


def _project_size(project, job_id):
    # Old jobs have no planned count. Never delay the dashboard for a warehouse query.
    import threading
    if job_id not in _sizes:
        _sizes[job_id]=0
        def resolve():
            from mining_bridge import list_projects
            _sizes[job_id]=next((p["asset_count"] for p in list_projects()["projects"] if p["name"]==project),0)
        threading.Thread(target=resolve,daemon=True).start()
    return _sizes[job_id]


def _runtime_version(folder, config):
    """Only report the stored route and a job-bound semantic artifact."""
    import sqlite3
    route=config.get("tsr_route") or {}
    raw=route.get("policy") or config.get("policy") or ""
    base="rc10m-front-v1-4178ea42ca6b-acb72cb22996"
    version={base:"RC10M",base+"+qc3-075":"RC10M + QC3",
             base+"+qc3-075-b2":"RC10M b2 + QC3","tsr-mining-1.0-rc3":"RC3"}.get(raw,raw)
    db=folder/"fine35-2.sqlite3"
    try:
        if db.is_file() and not db.is_symlink():
            with contextlib.closing(sqlite3.connect(db.resolve().as_uri()+"?mode=ro",uri=True,timeout=0)) as con:
                row=con.execute("SELECT value FROM metadata WHERE name='binding'").fetchone()
                binding=json.loads(row[0]) if row else {}
                if (binding.get("job")==folder.name and binding.get("detector")==route.get("sha256")
                        and len(binding.get("classes",[]))==35 and binding.get("review_only")
                        and con.execute("SELECT 1 FROM predictions LIMIT 1").fetchone()):
                    sem=binding.get("version","")
                    sem=re.sub(r"^rc16sem-lite-v(?P<num>[0-9]+)$",lambda m:"RC16 Lite v"+m["num"],sem)
                    return " + ".join(filter(None,(version,sem)))
    except (sqlite3.Error,OSError,TypeError,ValueError,AttributeError):
        return None
    return version


def _strategy_key(c, runtime):
    fields=("mode","policy","detector","tsr_route","tsr_hub","confidence","expand","secondary_review",
            "bump_router","fusion_preview","road_evidence","context_preview","mask_preview","reuse_tags",
            "encoder","similarity")
    data={k:c[k] for k in fields if c.get(k) is not None}
    release=c.get("perception_release")
    if isinstance(release,dict) and release.get("build"):
        data["build"]=release["build"]
    data["runtime"]=runtime
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def _assign_strategy_versions(rows, registry):
    """Allocate once per strategy. Keep retired numbers and never depend on list order."""
    import fcntl
    def read():
        keys=load(registry)
        if not isinstance(keys,list) or any(not re.fullmatch("[0-9a-f]{64}",k) for k in keys) or len(keys)!=len(set(keys)):
            raise ValueError("invalid strategy registry")
        return keys
    keys=read()
    requested=list(dict.fromkeys(t["screen"]["strategy_key"] for t in sorted(rows,key=lambda t:str(t["created"]))))
    if set(requested).difference(keys):
        # Directory lock stays stable when the registry is atomically replaced.
        fd=os.open(registry.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:
            fcntl.flock(fd,fcntl.LOCK_EX)
            keys=read()
            extra=[k for k in requested if k not in keys]
            if extra:
                keys.extend(extra)
                tmp=registry.with_suffix("."+uuid.uuid4().hex+".tmp")
                with tmp.open("x") as fp:
                    json.dump(keys,fp)
                    fp.flush()
                    os.fsync(fp.fileno())
                os.replace(tmp,registry)
                os.fsync(fd)
        finally:
            os.close(fd)
    for t in rows:
        sc=t["screen"]
        sc["strategy_version"]="V"+str(keys.index(sc["strategy_key"])+1)


def _tsr_request(folder):
    file=folder/"search-options.json"
    try:
        if not file.is_file() or file.is_symlink():return None
        data=load(file)
        if isinstance(data,dict) and data.get("job")==folder.name and type(data.get("tsr_switch")) is bool:
            return data["tsr_switch"]
    except (ValueError,OSError):
        pass
    return None


def task_rows():
    """Read compact task state only. Never open candidate manifests or source images."""
    rows=[]
    removed={k for k,p in projects().items() if p.get("deleted")}
    for path in ROOT.glob("*/status.json"):
        try:
            s=status(path.parent)
            c=s["config"]
            state=s["state"]
            title="以图搜图" if c["mode"]=="image" else "、".join(c["labels"]).strip()
            group=c.get("group_name") or c.get("project") or Path(c["directory"]).name
            target=c.get("reference_label") or title
            name=c.get("task_name") or (f"{group} · {title}" if group!=title else group)
            phase={"review":"待复核","empty":"无匹配","packing":"交付校验中","ready":"待下载","delivered":"已交付"}.get(state)
            mapped=("running" if state=="packing" else "done" if phase else state)
            scanned=s["scanned"]
            frames=s.get("planned",0)
            if not frames and c.get("project") and not c.get("per_second") and state in ("queued","running"):
                frames=(_project_size(c["project"],s["id"])+c["stride"]-1)//c["stride"]
            if not frames and c.get("source_format")=="image":
                frames=sum((s["source_files"]+c["stride"]-1)//c["stride"] for s in c.get("sources") or [c])
            if c.get("limit"):
                frames=min(frames or c["limit"],c["limit"])
            if phase:frames=scanned
            runtime=_runtime_version(path.parent,c)
            release=c.get("perception_release")
            route=c.get("tsr_route") or {}
            rows.append(dict(job=s["id"],module="CLEAN",displayName=name,created=s["created"],
                source=" · ".join(directory_list(c)) or c["project"],country="",state=mapped,
                done=scanned,frames=frames,n=s["matched"],error=s.get("error",""),
                training_eligible=False if state=="review" else None,
                screen=dict(task_id=s["id"],release=release.get("release") if isinstance(release,dict) else release,
                    tsr_active=bool(route),tsr_switch=_tsr_request(path.parent),
                    tsr_effective_cuts=s.get("tsr_effective_cuts") or {},
                    confidence=c.get("confidence"),qc_cut=route.get("qc3_cut"),qc_iou=route.get("qc3_iou"),
                    runtime_version=runtime,strategy_key=_strategy_key(c,runtime),
                    expand=c.get("expand"),reuse_tags=c.get("reuse_tags"),secondary_review=c.get("secondary_review"),
                    mode=c["mode"],group="legacy" if c.get("group") in removed else c.get("group") or "legacy",target=target,
                    groupName=group,phase=phase,unreadable=s["unreadable"],fps=s.get("fps"),
                    unreadable_videos=sum(part.get("unreadable_videos",0) for part in c.get("sources") or [c]),
                    resumable=s.get("resumable",False) and state in ("paused","review","stopped","failed"),
                    legacy_resume=can_continue_legacy(s),
                    stopping=s.get("stopping",False),
                    elapsed_seconds=s.get("elapsed_seconds"),recent_fps=s.get("recent_fps"),
                    router=c.get("bump_router"),
                    goals=c.get("goals",{}),counts=s.get("candidate_counts",{}),reason=s.get("finish_reason"),
                    road_sampling=c.get("road_sampling"),per_second=c.get("per_second",False),stride=c["stride"],limit=c["limit"],policy=c["policy"])))
        except (OSError,KeyError,TypeError,ValueError):
            continue
    registry=ROOT/"strategy-versions.json"
    if registry.is_file() and not registry.is_symlink() and ROOT.resolve()==Path("/data/avsynth/state/frame_screen"):
        try:
            _assign_strategy_versions([r for r in rows if r["screen"]["runtime_version"]],registry)
        except (OSError,ValueError,TypeError,ImportError):
            pass
    return rows


def delivery_frames(selected="",offset=0,limit=30):
    """Delivery approvals are whole-frame decisions, not confirmations of every box."""
    tasks=[]
    items=[]
    for file in _recent_files("approved.json"):
        d=file.parent
        if not re.fullmatch("[0-9a-f]{32}",d.name):continue
        try:
            keys=set(load(file))
            if not keys:continue
            cfg=load(d/"config.json")
            if cfg.get("validation_only") or cfg.get("paint_trial"):continue
            title=cfg.get("task_name") or ("以图搜图" if cfg["mode"]=="image" else "、".join(cfg.get("labels") or []))
            if not selected:selected=d.name
            if d.name==selected:
                items=[dict(id=r["sha256"],path=r["path"]) for r in load(d/"rows.json") if r["sha256"] in keys]
            tasks.append(dict(id=d.name,name=cfg.get("group_name") or cfg.get("project") or "历史未分组任务",
                              title=title,mode=cfg["mode"],group=cfg.get("group") or "legacy",count=len(keys)))
        except FileNotFoundError:
            continue
    offset=max(0,offset)
    return dict(ok=True,tasks=tasks,task=selected,items=items[offset:offset+limit],
                next=offset+limit if offset+limit<len(items) else 0)


def endpoint(handler,query,post=False):
    try:
        if post:
            if int(handler.headers.get("Content-Length") or 0)>7500000:raise ValueError("请求过大")
            return handler._send(200,dict(ok=True,job=command(handler._body())))
        if "paint_catalog" in query:
            return handler._send(200,dict(ok=True,**paint_catalog()))
        if "delivery_frames" in query:
            return handler._send(200,delivery_frames(query.get("task",[""])[0],int(query.get("offset",[0])[0])))
        if "tag_history" in query:
            return handler._send(200,dict(ok=True,reviews=frame_tags.history(ROOT,query["tag_history"][0])))
        if "tags" in query:
            result=frame_tags.search(ROOT,query.get("project",[""])[0],query.get("label",[]),
                query.get("state",["human"])[0],int(query.get("before",[0])[0]))
            result["project_names"]={"screen:"+gid:p.get("name","已删除项目 · "+gid[:6])
                                     for gid,p in projects().items()}
            return handler._send(200,result)
        key=query.get("id",[""])[0]
        if not key and "tag_frame" not in query:
            records=projects()
            groups=[p for p in records.values() if not p.get("deleted")]
            group=query.get("group",[""])[0]
            if records.get(group,{}).get("deleted"):group="legacy"
            mode=query.get("mode",[""])[0]
            jobs=[]
            legacy=False
            for path in _recent_files("status.json"):
                try:saved=load(path)
                except FileNotFoundError:continue
                if "active" in query:
                    if saved.get("state") in ("queued","running","packing"):
                        active=status(path.parent)
                        if active["state"] in ("queued","running","packing"):
                            jobs.append(active)
                    continue
                cfg=saved["config"]
                gid=cfg.get("group") or "legacy"
                if records.get(gid,{}).get("deleted"):gid="legacy"
                legacy |= gid=="legacy"
                if group and gid!=group:continue
                if mode and cfg["mode"]!=mode:continue
                if group or len(jobs)<60:jobs.append(status(path.parent))
            if legacy:groups.append(dict(id="legacy",name="历史未分组任务"))
            return handler._send(200,dict(ok=True,jobs=jobs,projects=groups,visual_prompt=visual_enabled() and os.getenv("FRAME_FUSION_PREVIEW")=="1"))
        if "tag_frame" in query:
            path,key=frame_tags.source(ROOT,query["tag_frame"][0])
            r={"path":path}
        else:d=job(key)
        if "image" in query or "tag_frame" in query:
            if "tag_frame" not in query:
                key=query["image"][0]
                if "delivery_only" in query and key not in load(d/"approved.json"):
                    raise ValueError("该帧已撤销确认")
                r=next(r for r in load(d/"rows.json") if r["sha256"]==key)
            raw,im,ext=read_image(r["path"])
            if sha(raw)!=key:raise ValueError("源图片已发生变化")
            if "thumb" in query:
                im.thumbnail((480,320))
                stream=io.BytesIO()
                im.save(stream,format="JPEG",quality=88)
                raw=stream.getvalue()
                ext="jpg"
            handler.send_response(200)
            handler.send_header("Content-Type","image/"+("jpeg" if ext=="jpg" else ext))
            handler.send_header("Cache-Control","private, no-store")
            handler.send_header("Content-Length",str(len(raw)))
            handler.end_headers()
            handler.wfile.write(raw)
            return
        if "download" in query:
            import fcntl
            with (d/"review.lock").open("a") as lock:
                fcntl.flock(lock,fcntl.LOCK_SH)
                if status(d)["state"] not in ("ready","delivered"):raise ValueError("尚未完成交付校验")
                handler.send_response(200)
                handler.send_header("Content-Type","application/zip")
                handler.send_header("Cache-Control","no-store")
                handler.send_header("Connection","close")
                handler.send_header("Content-Disposition","attachment; filename=frames-"+key+".zip")
                handler.end_headers()
                handler.close_connection=True
                try:stream_package(d,handler.wfile)
                except (BrokenPipeError,ConnectionResetError):return
                except Exception:
                    import traceback
                    traceback.print_exc()
                return
        return handler._send(200,dict(ok=True,job=detail(d,query.get("page",[1])[0],query.get("filter_label",[""])[0])))
    except (BrokenPipeError,ConnectionResetError):return
    except Exception as exc:return handler._send(400,dict(ok=False,error=str(exc)[:200]))


if __name__=="__main__":
    worker(sys.argv[1],sys.argv[2])
