import os,sys,tempfile,time,shutil,json
from pathlib import Path
sys.path.extend(["/opt/ue5_synth/dashboard","/opt/ue5_synth/tools"])
import classification_api as api,frame_screen as screen
from classify_common import *

RELEASE_DIR=Path("/opt/ue5_releases/frame-classify-integrated-20261231")
assert Path.cwd()==RELEASE_DIR
screen.ROOT=api.HERE/"test"/"state"/"frame_screen"
if screen.ROOT.exists():
    shutil.rmtree(screen.ROOT)
screen.ROOT.mkdir(exist_ok=True,parents=True)


def run(body):
    k=api.create(screen,body)["id"]
    print("submitted",k,flush=True)
    for _ in range(170):
        s=screen.status(screen.job(k))
        if s["state"] not in ("running","queued"):break
        time.sleep(1)
    print(s["state"],s.get("error"),s.get("candidate_counts"),s.get("selected_counts"),flush=True)
    assert s["state"]=="review",s
    assert any(r["job"]==k and r["screen"]["policy"]==VERSION for r in screen.task_rows())
    return k


with tempfile.TemporaryDirectory(dir="/opt/ad_mining/workspace") as root:
    for i in range(1,13):
        shutil.copyfile("/opt/ue5_releases/frame-time-20261231/repair/roads/%02d.jpg"%i,Path(root)/("%d.jpg"%(1781500000+900*i)))

    # 1. Multi-class balanced + single correction
    body=dict(name="隔离全链路测试",scheme="道路类型",labels=PRESETS["道路类型"],strategy="balanced",
              interval=dict(value=30,unit="min"),review7b=False,directories=[root])
    k=run(body)
    st,rows=api.view(screen,k)
    assert st["scanned"]==len(rows)==6
    r=rows[0]
    api.correct(screen,dict(id=k,number=0,sha256=r["sha256"],classes=["城市道路"]))
    assert api.view(screen,k)[1][0]["classes"]==["城市道路"]
    assert api.view(screen,k,"城市道路")[1]

    # 2. Quota + feedback/vector cache reuse
    k2=run(dict(body,strategy="quota",targets=dict.fromkeys(body["labels"],1)))
    st2,x=api.view(screen,k2)
    assert x[0].get("reused_correction") and st2["cache_hits"]==6

    # 3. Multi-label custom classes
    k3=run(dict(body,scheme="周边建筑",labels=["街边商铺","郊外树林","大型停车区"],multi=True,
                strategy="all",interval=dict(value=2,unit="frame")))
    assert api.view(screen,k3)[0]["scanned"]==6

    # 4. Single-class target mining + batch_correct + unmatched inspection
    k4=run(dict(name="单类高速测试",scheme="高速",labels=["高速"],single_target=True,
                strategy="quota",targets={"高速":2},interval=dict(value=2,unit="frame"),
                review7b=False,directories=[root]))
    st4,all4=api.view(screen,k4)
    assert st4["scanned"]==len(all4)==6
    assert st4["config"]["single_target"] is True
    assert st4["config"]["labels"]==["高速","未命中"]
    assert st4["candidate_counts"].get("高速",0)==4,st4["candidate_counts"]
    assert st4["selected_counts"].get("高速",0)==2,st4["selected_counts"]
    _,sub4=api.view(screen,k4,subset=True)
    assert len(sub4)==2 and all(item["classes"]==["高速"] for item in sub4)
    unmatched4=[item for item in all4 if item["classes"]==["未命中"]]
    assert len(unmatched4)==2
    batch_res=api.batch_correct(screen,dict(
        id=k4,
        items=[dict(number=unmatched4[0]["number"],sha256=unmatched4[0]["sha256"])],
        classes=["高速"],
    ))
    assert batch_res["updated"]==1
    st4_after,sub4_after=api.view(screen,k4,subset=True)
    assert st4_after["hit_count"]==5 and len(sub4_after)==2

    # 5. Binary pair classification (A vs B) bound to a project group
    put(screen.ROOT/"projects.json",{"proj_test":{"id":"proj_test","name":"测试项目组","directories":[root]}})
    k5=run(dict(name="二分类光照测试",scheme="光照",labels=["白天","夜晚"],group="proj_test",single_target=False,multi=False,
                strategy="all",interval=dict(value=2,unit="frame"),review7b=False))
    st5,rows5=api.view(screen,k5)
    assert st5["scanned"]==len(rows5)==6
    assert st5["config"]["group"]=="proj_test" and st5["config"]["group_name"]=="测试项目组"
    assert all(item["classes"][0] in ("白天","夜晚") for item in rows5)

    print("OK",flush=True)
