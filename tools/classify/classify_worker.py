#!/opt/ad_mining/venv/bin/python -B
"""Two-stage classifier for FrameScreen. Reads image references, never writes to sources."""
import os,sys,sqlite3,time,json,math,hashlib,traceback
from pathlib import Path
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,"/opt/ue5_synth/tools")
import frame_screen as screen,frame_time as sampling,mining_queue as queue
from classify_common import GLOSS,VERSION,UNMATCHED,sibling_negatives,load,put,selected,summarize,row_labels,digest

def bind():
    cfg=load(Path("/opt/ue5_synth/dashboard/scene_panel.json"))
    sdk=Path(cfg["release"])/"tools"
    if hashlib.sha256((sdk/"scene_adapter.py").read_bytes()).hexdigest()!=cfg["files"]["scene_adapter.py"]:
        raise RuntimeError("模型接口版本不一致")
    os.environ.update(SCENE_HUB_REGISTRY=cfg["registry"],SCENE_HUB_SHA256=cfg["pin"])
    sys.path.insert(0,str(sdk))
    try:
        import scene_adapter
        return scene_adapter,cfg["pin"]
    finally:
        sys.path.pop(0)


def inputs(cfg):
    if cfg["interval"]["unit"]!="frame":
        yield from sampling.inputs(screen,cfg)
        return
    if cfg.get("project"):
        yield from islice((p for p,_ in screen.project_paths(cfg)),0,None,cfg["stride"])
        return
    for root in screen.directory_roots(cfg):
        front=root/"Vin_device_2M"/"cam_st_x2f_front"
        if front.is_dir() and not front.is_symlink() and root in front.resolve().parents:
            def walk(p):
                with os.scandir(p) as entries:
                    for entry in entries:
                        if entry.is_dir(follow_symlinks=False):
                            yield from walk(entry.path)
                        elif entry.name.lower().endswith((".jpg",".png",".jpeg",".webp")) and entry.is_file(follow_symlinks=False):
                            yield sampling.timestamp(entry.path),entry.path
            seq=sorted(walk(front))
            if seq:
                for _,file in islice(seq,0,None,cfg["stride"]):
                    if front not in Path(file).resolve().parents:
                        raise ValueError("源路径已变化")
                    yield file
                continue
        part=dict(per_second=False)
        yield from islice(screen.directory_frames(root,part),0,None,cfg["stride"])


def build_prompts(model,cfg):
    """Return (positive_or_class_prompts, contrast_negative_prompts_for_single_target)."""
    cache_tr={}
    def english(value):
        if value in GLOSS:return GLOSS[value]
        if value.isascii():return value
        if value not in cache_tr:
            cache_tr[value]=model.call("translate",text=value)["value"]
        return cache_tr[value]
    known_schemes=("道路类型","天气","交通密度","光照","道路结构","特殊场景")
    scope="" if (cfg["scheme"] in known_schemes or cfg.get("single_target") and cfg["scheme"]==cfg["labels"][0]) else english(cfg["scheme"])+" : "
    if cfg.get("single_target"):
        target=cfg["labels"][0]
        t_en=english(target)
        pos_prompt="a dashcam photograph showing "+scope+t_en
        sibs,exhaustive=sibling_negatives(target)
        neg_list=["a dashcam photograph showing "+english(sib) for sib in sibs]
        if not exhaustive:
            # Never embed t_en inside negative prompts (SigLIP treats negated nouns as positive signal)
            neg_list.append("a dashcam photograph showing an unobstructed regular asphalt road with standard lane markings and routine traffic")
            neg_list.append("a dashcam photograph showing a clear routine street or motorway without any roadworks, crash or special facility")
        neg_list=list(dict.fromkeys(neg_list))[:6]
        return [pos_prompt,"not "+t_en],neg_list
    return ["a dashcam photograph showing "+scope+english(k) for k in cfg["labels"]],[]


def prompts(model,cfg):
    return build_prompts(model,cfg)[0]


def encode_texts(model,items):
    parts=[np.asarray(model.texts(items[k:k+8]),dtype=np.float32) for k in range(0,len(items),8)]
    out=np.concatenate(parts,axis=0) if len(parts)>1 else parts[0]
    if out.ndim!=2 or len(out)!=len(items) or not np.isfinite(out).all():
        raise ValueError("分类文本向量无效")
    return out


def collect(model,db,items,pin,state):
    keys=[digest([pin,"siglip-rgb-384",meta["sha256"]]) for im,meta in items]
    found={}
    missing={}
    for key,(image,meta) in zip(keys,items):
        record=db.execute("SELECT vector FROM embeddings WHERE id=?",(key,)).fetchone()
        if record:
            found[key]=np.frombuffer(record[0],dtype=np.float32)
        else:
            missing[key]=image
    if missing:
        vec=np.asarray(model.vectors([im.convert("RGB").resize((384,384)) for im in missing.values()]),dtype=np.float32)
        if vec.ndim!=2 or len(vec)!=len(missing) or not np.isfinite(vec).all():raise ValueError("图像向量无效")
        with db:
            for key,v in zip(missing,vec):
                db.execute("INSERT OR REPLACE INTO embeddings VALUES (?,?)",(key,v.tobytes()))
                found[key]=v
    state["cache_hits"]=state.get("cache_hits",0)+len(keys)-len(missing)
    state["cache_misses"]=state.get("cache_misses",0)+len(missing)
    return np.stack([found[k] for k in keys])


def scores_to_labels(scores,multi):
    order=sorted(range(len(scores)),key=lambda i:-scores[i])
    best=order[0]
    chosen=[best]
    if multi:
        chosen.extend(i for i in order[1:] if scores[best]-scores[i]<=.009)
    return chosen,scores[best]-scores[order[1]]


def vote(judge,images,question):
    if not images:
        return None
    ab=judge.vote(images,question,semantic=True)
    ba=judge.vote(images,question,swap=True,semantic=True)
    if not all(len(v)==3 and all(math.isfinite(s) and 0<=s<=1 for s in v) for v in (ab,ba)):
        raise ValueError("复核分数异常")
    i=int(np.argmax(ab));j=[1,0,2][int(np.argmax(ba))]
    if i!=j or i==2 or min(ab[i],ba[1-i])<.50:return None
    return i==0


def supporting_frames(rows,i):
    # Only actual frames in the same sequence; do not treat minutes-apart samples as adjacent.
    row=rows[i]
    p=Path(row["path"])
    near=[]
    if "/.ad-ref-v1/" in str(p):
        import source_frames
        reader=source_frames.reader()
        src=reader.source_path(str(p))
        tail=str(p).split("/.ad-ref-v1/")[-1].split("/")
        if len(tail)==3 and tail[1].isdigit() and reader.version(src)==tail[0]:
            center=int(tail[1])
            for k in (center-2,center-1,center+1,center+2):
                if k>=0:
                    near.append((k-center,reader.video_ref(src,tail[0],k,f"review_{k}.jpg")))
    else:
        try:
            center=sampling.timestamp(p)
            for k in (i-1,i+1):
                if 0<=k<len(rows) and adjacent(row,rows[k]):
                    near.append(((sampling.timestamp(rows[k]["path"])-center)/sampling.NS,rows[k]["path"]))
            if len(near)<2:
                with os.scandir(p.parent) as entries:
                    for entry in entries:
                        if entry.path==str(p) or not entry.name.lower().endswith((".jpg",".jpeg",".png",".webp")) or not entry.is_file(follow_symlinks=False):
                            continue
                        if not any(c.isdigit() for c in entry.name):continue
                        try:dt=(sampling.timestamp(entry.path)-center)/sampling.NS
                        except (ValueError,OSError):continue
                        if .02<=abs(dt)<=2:near.append((dt,entry.path))
        except (OSError,ValueError):return []
    item=screen._read_candidate(str(p))
    if not item or item[1]["sha256"]!=row["sha256"]:raise ValueError("复核图像发生变化")
    key=item[0].convert("RGB");key.thumbnail((768,448))
    seen={row["sha256"]}
    views=[(0,key)]
    for side in (-1,1):
        candidates=sorted((pair for pair in near if side*pair[0]>0),key=lambda pair:abs(abs(pair[0])-.4))
        for dt,path in candidates[:5]:
            other=screen._read_candidate(path)
            if other is None or other[1]["sha256"] in seen:continue
            seen.add(other[1]["sha256"])
            im=other[0].convert("RGB");im.thumbnail((448,252))
            views.append((dt,im))
            break
    return [im for _,im in sorted(views,key=lambda v:v[0])] if len(views)==3 else []


def refine(judge,rows,i,text,cfg):
    row=rows[i]
    views=supporting_frames(rows,i)
    if not views:
        row["review7b"]="相邻帧不足"
        return
    if cfg.get("single_target"):
        response=vote(judge,views,"Does the target driving scene match this description? "+text[0][:400]+"? Use only visible evidence.")
        if response is True:
            row_labels(row,cfg["labels"],[cfg["labels"][0]])
            row.update(ambiguous=False,review7b="支持")
        elif response is False:
            row_labels(row,cfg["labels"],[UNMATCHED])
            row.update(ambiguous=False,review7b="排除")
        else:
            row["review7b"]="分歧或证据不足"
        return
    order=sorted(range(len(text)),key=lambda j:-row["scores"][j])
    positive=[]
    for j in order[:min(4,len(text)) if cfg["multi"] else 2]:
        response=vote(judge,views,"Does the target driving scene match this description? "+text[j][:400]+"? Use only visible evidence.")
        if response:positive.append(cfg["labels"][j])
    if positive and (cfg["multi"] or len(positive)==1):
        row_labels(row,cfg["labels"],positive)
        row.update(ambiguous=False,review7b="支持")
    else:row["review7b"]="分歧或证据不足"


def adjacent(a,b):
    if "/.ad-ref-v1/" in a["path"]:return False
    if Path(a["path"]).parent!=Path(b["path"]).parent:
        return False
    try:
        return 0<abs(sampling.timestamp(a["path"])-sampling.timestamp(b["path"]))<=2*sampling.NS
    except (ValueError,OSError):
        return False


def publish(folder,status,rows):
    summarize(status,rows)
    put(folder/"rows.json",rows)
    put(folder/"status.json",status)


def execute(folder,st,paths=None,cache=None):
    cfg=st["config"]
    assert cfg["policy"]==VERSION
    adapter,pin=bind()
    st.update(state="running",started_at=time.time(),phase_name="枚举原始路径")
    put(folder/"status.json",st)
    if paths is None:
        paths=[]
        for path in inputs(cfg):
            if (folder/"stop").exists():raise InterruptedError()
            paths.append(path)
    if not paths:raise ValueError("未找到可用帧")
    st.update(planned=len(paths),phase_name="图文分类")
    put(folder/"status.json",st)
    cache=cache or screen.ROOT.parent/"classification-vectors-v1.sqlite3"
    if cache.is_symlink() or cache.parent.resolve()!=cache.parent:raise ValueError("缓存路径异常")
    rows=[]
    labels=cfg["labels"]
    single_target=bool(cfg.get("single_target"))
    corrections={}
    if cfg["feedback"]:
        for other in sorted(folder.parent.glob("*/config.json")):
            if other.parent==folder:continue
            try:
                if load(other,{}).get("scheme_id")==cfg["scheme_id"]:
                    corrections.update(load(other.parent/"classification-feedback.json",{}))
            except (ValueError,OSError):continue
    with closing(sqlite3.connect(cache,timeout=20)) as db,adapter.bound_models("ground") as model,ThreadPoolExecutor(4) as pool:
        db.execute("CREATE TABLE IF NOT EXISTS embeddings(id TEXT PRIMARY KEY, vector BLOB NOT NULL)")
        examples=[]
        for sha,names in list(corrections.items())[-256:]:
            cached=db.execute("SELECT vector FROM embeddings WHERE id=?",(digest([pin,"siglip-rgb-384",sha]),)).fetchone()
            if cached and set(names)<=set(labels):
                examples.append((np.frombuffer(cached[0],dtype=np.float32),names))
        text,neg_prompts=build_prompts(model,cfg)
        cfg.update(prompts=text,neg_prompts=neg_prompts,model_pin=pin)
        put(folder/"config.json",cfg)
        if single_target:
            encode_list=[text[0]]+neg_prompts
            all_vecs=encode_texts(model,encode_list)
            pos_vec=all_vecs[:1]
            neg_vecs=all_vecs[1:]
        else:
            text_vectors=encode_texts(model,text)
        last=None
        prev=0
        for offset in range(0,len(paths),8):
            if (folder/"stop").exists():raise InterruptedError()
            batch=list(pool.map(screen._read_candidate,paths[offset:offset+8]))
            items=[v for v in batch if v is not None]
            st["scanned"]+=len(batch);st["unreadable"]+=len(batch)-len(items)
            if not items:continue
            vectors=collect(model,db,items,pin,st)
            if single_target:
                s_pos=(vectors@pos_vec.T)[:,0]
                s_neg=(vectors@neg_vecs.T).max(axis=1)
                scores=np.column_stack([s_pos,s_neg])
            else:
                scores=vectors@text_vectors.T
            for (_,meta),raw,vec in zip(items,scores,vectors):
                if not np.isfinite(raw).all():raise ValueError("模型分数无效")
                smoothed=.85*raw+.15*last[1] if last and adjacent(last[0],meta) else raw
                last=(meta,raw)
                ids,gap=scores_to_labels(smoothed,cfg["multi"])
                row=dict(meta,scores=smoothed.tolist(),margin=float(gap),ambiguous=bool(gap<.008))
                chosen=[labels[k] for k in ids]
                row["model_classes"]=chosen
                old=corrections.get(row["sha256"])
                if old and set(old)<=set(labels):
                    chosen=old
                    row.update(reused_correction=True,ambiguous=False)
                elif examples and row["ambiguous"]:
                    close=[names for vector,names in examples if float(vector@vec)>=.97]
                    if len(close)>=2 and all(set(n)==set(close[0]) for n in close):
                        chosen=close[0]
                        row["neighbor_suggestion"]=True
                row_labels(row,labels,chosen)
                rows.append(row)
            if time.monotonic()-prev>5:
                st["elapsed_seconds"]=round(time.time()-st["started_at"],2)
                publish(folder,st,rows);prev=time.monotonic()
    if not rows:raise ValueError("没有可读取的帧")
    pending=[i for i,x in enumerate(rows) if x["ambiguous"]] if cfg["review7b"] else []
    st.update(review_total=len(pending),review_done=0,phase_name="等待 7B" if pending else "整理结果")
    publish(folder,st,rows)
    deadline=time.monotonic()+150
    while pending:
        if (folder/"stop").exists():raise InterruptedError()
        try:
            with adapter.bound_models("vote") as judge:
                st["phase_name"]="7B 复核"
                while pending:
                    if (folder/"stop").exists():raise InterruptedError()
                    refine(judge,rows,pending[0],text,cfg)
                    pending.pop(0);st["review_done"]+=1
                    if st["review_done"]%4==1:publish(folder,st,rows)
                    deadline=time.monotonic()+150
        except (adapter.GpuBusy,RuntimeError) as err:
            if "busy" not in str(err).lower() and not isinstance(err,adapter.GpuBusy):raise
            if time.monotonic()>=deadline:
                st["review_warning"]="模型繁忙，剩余低置信度帧保留初判"
                break
            time.sleep(3)
    st.update(state="review",phase_name="待复核",finish_reason="exhausted",finished_at=time.time(),elapsed_seconds=round(time.time()-st["started_at"],2))
    publish(folder,st,rows)


def main():
    key=sys.argv[1]
    folder=screen.job(key)
    assert folder.resolve()==Path.cwd() and folder.parent.resolve() in (Path("/data/avsynth/state/frame_screen"),HERE/"test"/"state"/"frame_screen")
    for _ in range(100):
        st=load(folder/"status.json",{})
        if st.get("pid")==os.getpid():break
        time.sleep(.1)
    else:raise RuntimeError("任务未就绪")
    try:
        while True:
            if (folder/"stop").exists():raise InterruptedError()
            with queue.permit(folder.parent.parent/"clip_flow",key) as lease:
                if lease is not None:
                    execute(folder,st)
                    break
            time.sleep(2)
    except InterruptedError:
        st.update(state="stopped",phase_name="已停止",finish_reason="stopped")
        put(folder/"status.json",st)
    except Exception as exc:
        traceback.print_exc()
        st.update(state="failed",phase_name="失败",error=str(exc)[:240])
        put(folder/"status.json",st)
if __name__=="__main__":main()
