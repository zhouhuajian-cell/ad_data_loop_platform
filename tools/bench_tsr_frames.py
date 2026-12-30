"""Compare queued detectors on identical source pixels, outside production."""
from pathlib import Path
from contextlib import ExitStack
import fcntl, hashlib, json, os, sys, time
from PIL import Image

def main():
    tools,job,dest=map(Path,sys.argv[1:4])
    sys.path.insert(0,str(tools.resolve()))
    import rc10_frame as route
    route.isolate()
    hub=json.loads(Path("/opt/ue5_synth/dashboard/scene_panel.json").read_bytes())
    os.environ.update(SCENE_HUB_REGISTRY=hub["registry"],SCENE_HUB_SHA256=hub["pin"])
    cfg=json.loads((job/"config.json").read_bytes())
    cfg["tsr_route"]=route.contract()
    hold_only = len(sys.argv)>4 and sys.argv[4]=="hold"
    source=Path(cfg["directory"])
    files=[] if hold_only else sorted(source.glob("*.jpg"))
    assert hold_only or (len(files)>=300 and "2M" in source.name)
    panels=[(str(x),"RO") for x in files[:18]+files[45:585:30]]
    held=json.loads(Path("/data/models/tsr_sign_global/runs/rc15-20261229/locked/hold.inputs").read_bytes())
    panels.extend((r["path"],r["country"]) for r in held[::16][:24])
    if hold_only:
        panels=[(r["path"],r["country"]) for r in held]
    elif len(sys.argv)>4:
        panels=panels[:int(sys.argv[4])]
    with ExitStack() as locks:
        for path in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
            lease=locks.enter_context(open(path,"r+"))
            fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        start=time.monotonic()
        results=[]
        with route.frame_signs(cfg) as detector:
            init=time.monotonic()-start
            print("init",round(init,3),flush=True)
            for i in range(0,len(panels),6):
                begin=time.monotonic()
                pending=[]
                for filename,country in panels[i:i+6]:
                    data=Path(filename).read_bytes()
                    from io import BytesIO
                    image=Image.open(BytesIO(data)).convert("RGB")
                    pending.append((image,dict(path="/"+country+"/"+Path(filename).name,sha256=hashlib.sha256(data).hexdigest())))
                infer=time.monotonic()
                rows=detector.match_frames(pending)
                assert len(rows)==len(pending)
                end=time.monotonic()
                results.append(dict(start=i,io=infer-begin,elapsed=end-infer,
                      predictions=[dict(sha=meta["sha256"],hits=hits) for (_,meta),hits in zip(pending,rows)]))
                print(i,"batch",round(end-infer,3),"read",round(infer-begin,3),flush=True)
                dest.write_text(json.dumps(dict(startup=init,batches=results,stats=detector.stats),allow_nan=False))
        print("done",len(panels),round(time.monotonic()-start,3))

if __name__=="__main__":
    main()
