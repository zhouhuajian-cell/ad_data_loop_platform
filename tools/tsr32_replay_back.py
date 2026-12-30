"""Read-only replay on the reported sign back plus adjacent source frames."""
from contextlib import ExitStack
from pathlib import Path
import fcntl, json, hashlib, os, sys, time
import numpy as np, cv2
from PIL import Image

def replay(path):
    cfg=json.loads(Path('/opt/ue5_synth/dashboard/rc10_frame_fast.json').read_bytes())
    sys.path.insert(0,cfg['release']+'/tools')
    import rc10_frame as route
    assert cfg['route']==route.contract()
    hub=json.loads(Path('/opt/ue5_synth/dashboard/scene_panel.json').read_bytes())
    os.environ.update(SCENE_HUB_REGISTRY=hub["registry"],SCENE_HUB_SHA256=hub["pin"])
    files=sorted(path.parent.glob("*.jpg"));i=files.index(path)
    batch=[]
    for p in files[i-3:i+4]:
        raw=p.read_bytes()
        import io
        im=Image.open(io.BytesIO(raw)).convert("RGB")
        batch.append((im,dict(path=str(p),sha256=hashlib.sha256(raw).hexdigest())))
    assert len(batch)==7 and batch[3][1]["path"]==str(path)
    with ExitStack() as locks:
        for path in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
            lease=locks.enter_context(open(path,"r+"))
            fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with route.frame_signs(dict(tsr_route=cfg["route"],tsr_hub=hub["pin"],confidence=.35,labels=["traffic sign"])) as model:
            outputs=model.match_frames(batch[:4])+model.match_frames(batch[4:])
        import tsr_sem_rc16 as sem
        engine=sem.RC16SemanticEngine()
        img=np.asarray(batch[3][0])[:,:,::-1].copy()
        print("forced legacy box",engine.classify(img,[[729,457,757,483]],country="RO"))
        for (_,r),hits in zip(batch,outputs):
            print(Path(r["path"]).name,[(h["box"],round(h["score"],4)) for h in hits])
        Path("back-replay.json").write_text(json.dumps(outputs))
        im=batch[3][0];im.crop((691,432,798,542)).resize((321,330)).save("rear.jpg",quality=96)
if __name__=="__main__":replay(Path(sys.argv[1]))
