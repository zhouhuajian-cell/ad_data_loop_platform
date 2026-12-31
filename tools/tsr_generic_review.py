"""Resumable general 35-class review of published TSR candidates only."""
import argparse
from contextlib import ExitStack
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time

from tsr_geometry import review_box

VERSION="tsr-35-general-1.0-rc2"
HEADS=("AT","BR","CZ","DE","ID","RU","SK","TH")
DETECTOR="a9cc596b2898ef8564a1796630b702336254accc714c3573db8568c3630a7c0e"


def read(path):
    return json.loads(path.read_bytes())


def key(row):
    boxes=[h["box"] for h in row["hits"]]
    return row["sha256"]+":"+hashlib.sha256(json.dumps(boxes,separators=(",",":")).encode()).hexdigest()


def setup(db,binding):
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS metadata(name TEXT PRIMARY KEY,value TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS predictions(id TEXT PRIMARY KEY, result TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS failures(id TEXT PRIMARY KEY, error TEXT, retry REAL)")
    with db:
        text=json.dumps(binding,sort_keys=True)
        db.execute("INSERT OR IGNORE INTO metadata VALUES ('binding',?)",(text,))
        if db.execute("SELECT value FROM metadata WHERE name='binding'").fetchone()[0]!=text:
            raise ValueError("candidate classification release mismatch")


def publish(db,progress):
    with db:
        db.execute("INSERT OR REPLACE INTO metadata VALUES('progress',?)",(json.dumps(dict(progress,updated=time.time())),))


class General:
    def __init__(self,release,panel):
        import torch
        from tsr_country import FineHeads
        if torch.cuda.is_available():
            raise RuntimeError("review process must be CPU-only")
        self.torch=torch
        self.release=release
        self.panel=panel
        self.stack=None
        self.local=None
        self.mode="cpu"
        self.features=FineHeads(release,self.vectors)
        self.classes=sorted(release.classes,key=lambda code:release.classes[code]["id"])
        self.models=[]
        self.support=torch.zeros(len(self.classes))
        for cc in HEADS:
            a,b,proto,temp,labels=self.features.load(cc)
            idx=[self.classes.index(label) for label in labels]
            self.support[idx]+=1
            self.models.append((idx,a,b,proto,temp))
        if not (self.support>0).all():
            raise ValueError("incomplete taxonomy")

    def idle_hub(self):
        # Cooperate only after this scan has finished. A new foreground job wins.
        import fcntl
        import scene_adapter
        from tsr_country import digest
        with ExitStack() as locks:
            for path in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
                lease=locks.enter_context(open(path,"a"))
                fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
            if self.stack is None or time.monotonic()>self.next_check:
                free=int(subprocess.check_output(["nvidia-smi","-i","0","--query-gpu=memory.free",
                          "--format=csv,noheader,nounits"],text=True,timeout=3))
                if free<2600:
                    raise BlockingIOError("GPU reserve")
                self.next_check=time.monotonic()+3
            if self.stack is None:
                config=read(self.panel)
                if digest(config["registry"])!=config["pin"]:
                    raise ValueError("Hub version changed")
                spec=read(Path(config["registry"]))["profiles"]["production"]
                with ExitStack() as opening:
                    self.hub=opening.enter_context(scene_adapter._client_process(spec,"production",config["pin"]))
                    self.stack=opening.pop_all()
            yield self.hub

    def vectors(self,crops):
        from contextlib import contextmanager
        if self.mode=="idle-hub":
            try:
                with contextmanager(self.idle_hub)() as hub:
                    return hub.vectors(crops)
            except (BlockingIOError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
                if self.stack:
                    self.stack.close()
                    self.stack=None
                self.mode="cpu"
                self.cooldown=time.time()+90
                print("CPU fallback",type(exc).__name__,flush=True)
        if self.local is None:
            from transformers import AutoProcessor,SiglipVisionModel
            path=self.release.data["backbones"][0]
            self.proc=AutoProcessor.from_pretrained(path,local_files_only=True)
            self.local=SiglipVisionModel.from_pretrained(path,local_files_only=True).cpu().eval()
        pixels=self.proc(images=crops,return_tensors="pt")["pixel_values"]
        return self.local(pixel_values=pixels).pooler_output.float()

    def classify(self,row):
        from PIL import Image
        torch=self.torch
        raw=Path(row["path"]).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row["sha256"]:
            raise ValueError("candidate source changed")
        im=Image.open(io.BytesIO(raw)).convert("RGB")
        if im.size!=(row["width"],row["height"]):
            raise ValueError("source dimensions changed")
        results=[]
        with torch.inference_mode():
            for start in range(0,len(row["hits"]),2):
                crops=[]
                boxes=[]
                for hit in row["hits"][start:start+2]:
                    if hit.get("model_sha256")!=DETECTOR or hit.get("expanded"):
                        raise ValueError("unexpected detection")
                    bounds=review_box(im,hit)
                    boxes.append(bounds)
                    x,y,r,b=bounds
                    if not (0<=x<r<=im.width and 0<=y<b<=im.height):
                        raise ValueError("invalid box")
                    pad=max(r-x,b-y)*.14
                    crops.append(im.crop((max(0,int(x-pad)),max(0,int(y-pad)),
                                          min(im.width,int(r+pad)),min(im.height,int(b+pad)))))
                z=self.features.features(crops)
                sums=torch.zeros((len(crops),len(self.classes)))
                for idx,a,b,proto,temp in self.models:
                    logits=.48*a(z)+.37*b(z)+.15*(z@proto.T)*14
                    sums[:,idx]+=torch.softmax(logits/temp,dim=1)
                # Average only among heads with this code, shrink single-head estimates.
                sums/=self.support+1
                scores=sums/sums.sum(1,keepdim=True)
                if not torch.isfinite(scores).all():
                    raise RuntimeError("invalid class scores")
                for vec,bounds in zip(scores,boxes):
                    i=int(vec.argmax())
                    results.append(dict(review_box=bounds,fine_id=i,fine_code=self.classes[i],fine_score=round(float(vec[i]),6),
                                        needs_review=True,fine_model=VERSION,country="RO",backend=self.mode))
        return results


def main(folder,manifest,panel):
    import fcntl
    import torch
    from tsr_country import Release,digest
    import cv2
    cv2.setNumThreads(1)
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)
    lock=open(folder/"fine35.lock","a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    release=Release(manifest,manifest.parent.name,evaluation=True)
    cfg=read(folder/"config.json")
    if (cfg.get("expand") or cfg.get("tsr_route",{}).get("sha256")!=DETECTOR
            or "RO" not in Path(cfg["source_root"]).parts):
        raise ValueError("requires RO primary-only V2 job")
    model=General(release,panel)
    binding=dict(job=folder.name,version=VERSION,code=digest(__file__),snapshot=release.pin,
                 geometry=digest(Path(__file__).with_name("tsr_geometry.py")),
                 detector=DETECTOR,country="RO",heads=HEADS,review_only=True,
                 classes={c:release.classes[c]["cn_name"] for c in model.classes})
    db=sqlite3.connect(folder/"fine35-2.sqlite3",timeout=15)
    setup(db,binding)
    failures={}
    while True:
        state=read(folder/"status.json")
        rows=read(folder/"rows.json")
        todo={key(r):r for r in rows}
        done={k:n for k,n in db.execute("SELECT id,json_array_length(result) FROM predictions") if k in todo}
        total=sum(len(r["hits"]) for r in rows)
        progress=dict(rows=len(rows),boxes=total,done=len(done),classified=sum(done.values()),
                      detector_state=state["state"],errors=0,mode=model.mode)
        finished=state["state"] in ("review","empty","ready","delivered","stopped") and not state.get("resumable")
        pending=[k for k in todo if k not in done]
        # Give explicitly requested images priority without queuing any new sources.
        priority=folder/"fine35-priority.json"
        if priority.is_file():
            requested=set(read(priority))
            pending.sort(key=lambda k:todo[k]["sha256"] not in requested)
        if finished and not pending and state["matched"]==len(rows):
            publish(db,dict(progress,completed=True))
            print("complete",progress,flush=True)
            return
        publish(db,progress)
        start=time.monotonic()
        for k in pending:
            if time.monotonic()-start>30:
                break
            if failures.get(k,0)>time.time():
                continue
            model.mode="idle-hub" if finished and time.time()>getattr(model,"cooldown",0) else "cpu"
            try:
                result=model.classify(todo[k])
            except (ValueError,OSError) as exc:
                failures[k]=time.time()+180
                with db:
                    db.execute("INSERT OR REPLACE INTO failures VALUES(?,?,?)",(k,str(exc)[:180],failures[k]))
                progress["errors"]+=1
                continue
            with db:
                db.execute("INSERT OR IGNORE INTO predictions VALUES(?,?)",(k,json.dumps(result)))
                db.execute("DELETE FROM failures WHERE id=?",(k,))
            progress.update(done=progress["done"]+1,classified=progress["classified"]+len(result),mode=model.mode)
            if progress["done"]%5==1:
                publish(db,progress)
        progress["errors"]=db.execute("SELECT COUNT(*) FROM failures").fetchone()[0]
        publish(db,progress)
        print(progress,flush=True)
        if progress["done"]==len(done):
            time.sleep(10)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("folder","manifest","panel"):
        parser.add_argument(name,type=Path)
    main(**vars(parser.parse_args()))
