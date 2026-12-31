import os,sys,tempfile,time,shutil,json
from pathlib import Path
sys.path.extend(["/opt/ue5_synth/dashboard","/opt/ue5_synth/tools"])
import classification_api as api,frame_screen as screen
from classify_common import *
assert Path.cwd()==Path("/opt/ue5_releases/frame-classify-20261231")
screen.ROOT=api.HERE/"test"/"state"/"frame_screen"
screen.ROOT.mkdir(exist_ok=True,parents=True)
def run(body):
    k=api.create(screen,body)["id"]
    print("submitted",k,flush=True)
    for _ in range(170):
        s=screen.status(screen.job(k))
        if s["state"] not in ("running","queued"):break
        time.sleep(1)
    print(s["state"],s.get("error"),s.get("candidate_counts"),s.get("selected_counts"),flush=True)
    assert s["state"]=="review"
    assert any(r['job']==k and r['screen']['policy']==VERSION for r in screen.task_rows())
    return k

with tempfile.TemporaryDirectory(dir="/opt/ad_mining/workspace") as root:
    for i in range(1,13):
        shutil.copyfile("/opt/ue5_releases/frame-time-20261231/repair/roads/%02d.jpg"%i,Path(root)/("%d.jpg"%(1781500000+900*i)))
    body=dict(name="隔离全链路测试",scheme="道路类型",labels=PRESETS["道路类型"],strategy="balanced",
              interval=dict(value=30,unit="min"),review7b=False,directories=[root])
    k=run(body)
    st,rows=api.view(screen,k)
    assert st["scanned"]==len(rows)==6
    r=rows[0]
    api.correct(screen,dict(id=k,number=0,sha256=r["sha256"],classes=["城市道路"]))
    assert api.view(screen,k)[1][0]["classes"]==["城市道路"]
    assert api.view(screen,k,"城市道路")[1]
    k2=run(dict(body,strategy="quota",targets=dict.fromkeys(body["labels"],1)))
    st2,x=api.view(screen,k2)
    assert x[0].get("reused_correction") and st2["cache_hits"]==6
    k3=run(dict(body,scheme="周边建筑",labels=["街边商铺","郊外树林","大型停车区"],multi=True,strategy="all",interval=dict(value=2,unit="frame")))
    assert api.view(screen,k3)[0]["scanned"]==6
    print("OK",flush=True)
