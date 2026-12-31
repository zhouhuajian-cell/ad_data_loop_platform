#!/opt/ad_mining/venv/bin/python -B
import os,sys,json,time,uuid
from pathlib import Path
base=Path(__file__).resolve().parent
tools=Path('/opt/ue5_synth/tools')
sys.path.insert(0,str(tools))
os.environ.update(TMPDIR=str(base/"tmp"),XDG_CACHE_HOME=str(base/"tmp"),HF_HOME="/root/.cache/huggingface",AD_VIN_DISK_CACHE="0",HF_HUB_OFFLINE="1",OPENBLAS_NUM_THREADS="1")
import frame_time as timer,mining_queue as queue
timer.bind_engine(tools/"frame_screen.py")
import frame_screen as screen
classes=["城市道路","非城市道路","高速"]
prompts=[
 "urban street with sidewalks, buildings and an intersection","driving down a town street with buildings and parked cars","a residential city road, with traffic lights or pedestrian crossings",
 "a rural undivided country road surrounded by open fields","a winding narrow mountain road between trees outside a town","an ordinary two way road through countryside or a forest",
 "a controlled access motorway with a median barrier and multiple traffic lanes","a divided expressway with highway signs, a hard shoulder and guardrails","a motorway on ramp or off ramp connected to a highway",
 "a stationary view inside a parking lot with marked parking bays","a gas station forecourt or parked at a service area","a parked car facing a wall, building or sidewalk instead of driving on a road"]
from concurrent.futures import ThreadPoolExecutor

def sample_directory(source):
    root=Path(source).resolve(strict=True)
    front=root/"Vin_device_2M"/"cam_st_x2f_front"
    if root not in front.resolve().parents or front.is_symlink():
        raise ValueError("原图路径异常")
    def scan(path):
        with os.scandir(path) as entries:
            for e in entries:
                if e.is_dir(follow_symlinks=False):
                    yield from scan(e.path)
                elif e.name.lower().endswith((".jpg",".jpeg",".png",".webp")) and e.is_file(follow_symlinks=False):
                    yield timer.timestamp(e.path),e.path
    ordered=sorted(scan(front))
    if not ordered:raise ValueError("未找到2M前视原始帧")
    return len(ordered),[p for t,p in ordered[::300]]


def classify(folder,cfg,status,*args):
    import torch
    model=screen.ObjectEncoder(cfg)
    enc=model.proc(text=prompts,padding="max_length",return_tensors="pt")
    with torch.inference_mode():
        text=torch.nn.functional.normalize(model.model.get_text_features(**{k:v.to(model.device) for k,v in enc.items()}).float(),dim=-1).cpu()
    cfg.update(perception_release=screen.core.release_record("frame-clean",screen.MODEL))
    screen.dump(folder/"config.json",cfg)
    files=[]
    assert cfg["stride"]==300 and cfg["interval"]==dict(unit="frame",value=300)
    with ThreadPoolExecutor(3) as pool:
        for source,(count,paths) in zip(cfg["directories"],pool.map(sample_directory,cfg["directories"])):
            if (folder/"stop").exists():raise InterruptedError()
            files.extend(paths)
            status.setdefault("directory_progress",[]).append([source,count,len(paths)])
            screen.dump(folder/"status.json",status)
            print(source,count,len(paths),flush=True)
    status["planned"]=len(files)
    screen.dump(base/"road300-samples.json",files)
    reader=ThreadPoolExecutor(4)
    screen.dump(folder/"approved.json",[])
    reviewed={(x["path"],x["sha256"]):x for x in json.load(open(base/"road-types.json"))}
    results=[]
    other=[]
    raw=[]
    for offset in range(0,len(files),6):
        if (folder/"stop").exists():raise InterruptedError()
        batch=list(reader.map(screen._read_candidate,files[offset:offset+6]))
        status["scanned"]+=len(batch)
        valid=[x for x in batch if x is not None]
        status["unreadable"]+=len(batch)-len(valid)
        if valid:
            sims=(model.features([x[0] for x in valid]).float().cpu()@text.T).reshape(len(valid),4,3).mean(2)
            if not torch.isfinite(sims).all():raise ValueError("invalid model output")
            for (image,meta),scores in zip(valid,sims.tolist()):
                order=sorted(range(4),key=lambda k:-scores[k])
                best=order[0]
                margin=scores[best]-scores[order[1]]
                prediction=(classes+["非道路"])[best]
                entry=reviewed.get((meta["path"],meta["sha256"]))
                label=entry["kind"] if entry else prediction
                raw.append(dict(path=meta["path"],sha256=meta["sha256"],prediction=prediction,
                                scores=scores,final=label,checked=bool(entry)))
                if label=="非道路":
                    other.append(meta)
                    continue
                score=round(scores[classes.index(label)],6)
                hit=dict(label=label,score=score,region=True,box=[0,0,image.width,image.height],priority=False)
                results.append(dict(meta,hits=[hit],score=score,road_scores=dict(zip(classes+["非道路"],scores)),road_margin=margin,model_label=prediction,visual_check=bool(entry)))
        if offset%120 and offset+6<len(files):continue
        screen.dump(base/"road300-predictions.json",raw)
        screen.dump(base/"road300-nonroad.json",other)
        status["nonroad_count"]=len(other)
        status.update(matched=len(results),published=len(results),candidate_counts={k:sum(r['hits'][0]['label']==k for r in results) for k in classes})
        screen.dump(folder/"rows.json",results)
        screen.dump(folder/"status.json",status)
    reader.shutdown()
    if not raw:raise ValueError("原路径没有可读抽样图")
    status.update(state="review" if results else "empty",finish_reason="exhausted")
if __name__=="__main__":
    assert screen.ROOT.resolve()==Path("/data/avsynth/state/frame_screen")
    if sys.argv[1:]==["submit"]:
        from screen_project_removal import submission
        with submission(screen.ROOT):
            cfg=json.load(open(base/"input.json"))
            assert len(cfg["directories"])==3 and cfg["interval"]=={"unit":"min","value":30}
            assert cfg["directories"]==screen.projects()[cfg["group"]]["directories"]
            cfg.update(stride=300,interval=dict(unit="frame",value=300),task_name="西班牙 ES · 道路三分类 · 11月12–14日 · 每300帧",labels=classes,target="",policy="road-scene-siglip-v2-visual-check",expand=False,reuse_tags=False,incremental=False)
            key=uuid.uuid4().hex
            with (base/"road300.id").open("x") as f:f.write(key)
            folder=screen.job(key)
            folder.mkdir(mode=0o700)
            screen.dump(folder/"config.json",cfg)
            state=dict(planned=4128,id=key,created=time.time(),state="queued",scanned=0,matched=0,unreadable=0,duplicates=0,config=cfg)
            screen.PYTHON=str(Path(__file__).resolve())
            screen.start(folder,state,"search")
            print(key,state["pid"])
    else:
        worker,key,action=sys.argv[1:]
        assert screen.job(key).resolve()==Path.cwd() and key==(base/"road300.id").read_text() and action=="search"
        screen._screen=classify
        while True:
            if Path("stop").exists():
                screen.worker(key,action)
                break
            with queue.permit(screen.ROOT.parent/"clip_flow",key) as slot:
                if slot is not None:
                    screen.worker(key,action)
                    break
            time.sleep(2)
