from pathlib import Path
import os,sys,time,json
base=Path.cwd()
assert base==Path("/opt/ue5_releases/frame-time-20261231/repair")
cfg=json.load(open("input.json"))
cfg.update(limit=2)
import uuid
key=uuid.uuid4().hex
print(key,flush=True)
out=base/"state"/"frame_screen"
folder=out/key
folder.mkdir(exist_ok=False,parents=True)
os.environ.update(FRAME_SCREEN_DIR=str(out))
sys.path.append("/opt/ue5_synth/tools")
import frame_time
state=dict(id=key,state="queued",created=time.time(),scanned=0,matched=0,unreadable=0,duplicates=0,config=cfg,pid=os.getpid())
(folder/"config.json").write_text(json.dumps(cfg))
(folder/"status.json").write_text(json.dumps(state))
os.chdir(folder)
# Non-production worker roots do not install review compatibility automatically.
import frame_review_compat,frame_tags
frame_tags.batch_reviews=frame_review_compat.batch_reviews
frame_tags.rejected=frame_review_compat.rejected
frame_time.run("/opt/ue5_synth/tools/frame_screen.py",key,"search")
s=json.load(open("status.json"))
print(s["state"],s["scanned"],s["matched"],s.get("error"))
assert s["scanned"]==2 and s["state"]!="failed"
