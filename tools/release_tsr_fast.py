"""Build a separate worker, leaving previously submitted jobs on their original SDK."""
from pathlib import Path
import hashlib, json, os, sys, shutil
BASE=Path(__file__).resolve().parent
TOOLS=BASE/"scene/tools"
PANEL=Path("/opt/ue5_synth/dashboard")
VIEW=PANEL/"v2/index.html"
SDK=PANEL/"scene_panel.py"
PIN=PANEL/"rc10_frame_fast.json"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def replace(body, old, new):
    if body.count(old)!=1:
        raise ValueError(old)
    return body.replace(old,new)


def check():
    old,new=[json.loads((BASE/file).read_bytes()) for file in ("old.json","b2final.json")]
    def flatten(d):
        return [r for batch in d["batches"] for r in batch["predictions"]]
    assert len(flatten(old))==len(flatten(new))==60
    assert old["stats"]["checked"]==new["stats"]["checked"]==100
    for x,y in zip(flatten(old),flatten(new)):
        assert x["sha"]==y["sha"] and len(x["hits"])==len(y["hits"])
        for a,b in zip(x["hits"],y["hits"]):
            for k in ("source","box","tsr_class","country","label","cut"):
                assert a[k]==b[k]
            assert abs(a["score"]-b["score"])<.001
            for k in ("matched","class_id","unavailable","mode"):
                assert a["qc3_check"][k]==b["qc3_check"][k]
    before,after=[sum(r["elapsed"] for r in d["batches"]) for d in (old,new)]
    assert after<before and new["stats"]["peak_mib"]<6000
    print("verified",before,after)


def stage():
    assert not PIN.exists() and not (BASE/"before.py").exists()
    assert sha(SDK)=="0428634a85a21a7c0513ecc31969ca8848095a66ad52d1c028242722b647095b"
    assert sha(VIEW)=="1fc4350ef863cf9a56dd749731f6f7f3c8813da019e4255ae69a9405397e648c"
    prev=json.loads((PANEL/"rc10_frame_pin.json").read_bytes())
    for name,digest in prev["files"].items():
        if name not in ("rc10_frame.py","rc10_frame_gpu.py"):
            assert sha(TOOLS/name)==digest,name
    shutil.copy2(SDK,BASE/"before.py")
    shutil.copy2(VIEW,BASE/"before.html")
    worker=TOOLS/"frame_screen.py"
    worker.write_text(replace(worker.read_text(),"    rows.sort(key=candidate_score, reverse=True)",'''    if cfg.get("tsr_route"):
        from tsr_track_rank import annotate_tracks
        status["tsr_tracks"]=annotate_tracks(rows)
    rows.sort(key=candidate_score, reverse=True)'''))
    sys.path.insert(0,str(TOOLS))
    import rc10_frame as engine
    files={name:sha(TOOLS/name) for name in [*prev["files"],"tsr_track_rank.py"]}
    pin=dict(prev,policy=engine.VERSION,files=files,route=engine.contract(),release=str(TOOLS.parent))
    assert pin["policy"]==prev["policy"]+"-b2"
    (BASE/"fast.json").write_text(json.dumps(pin,indent=2))
    body=replace(SDK.read_text(),'        use_new=inner.get("action")=="search" and rc["enabled"]','''        fast=json.loads(CONFIG.with_name("rc10_frame_fast.json").read_bytes())
        if inner.get("action")=="search" and fast["enabled"] and rc["enabled"]:
            rc=fast
        use_new=inner.get("action")=="search" and rc["enabled"]''')
    body=replace(body,'            use_new=json.loads(job.read_bytes()).get("tsr_route",{}).get("policy")==rc["policy"]','''            job_policy=json.loads(job.read_bytes()).get("tsr_route",{}).get("policy")
            if job_policy==fast["policy"]:
                rc=fast
            use_new=job_policy==rc["policy"]''')
    compile(body,str(SDK),"exec")
    compile(worker.read_text(),str(worker),"exec")
    (BASE/"fast.py").write_text(body)
    view=PANEL/"v2/assets/Switch-e08d75734e8f.js"
    assert sha(view)=="e08d75734e8f3d7b4b0f53a26790276fddf42d0ce4bb3ed8de9097029c17a0c7"
    code=replace(view.read_text(),'l.review_kind&&l.review_kind!=="普通候选"', '''l.hits?.some(hit=>hit.tsr_track?.best&&hit.tsr_track.count>1&&(!a.value.filter_label||a.value.filter_label===hit.label))?(n(),s("span",{key:"track",title:"同一标牌在相邻帧中的推荐画面，仍需人工确认",style:{color:"#56cfac"}},"跨帧优选")):r("",!0),l.review_kind&&l.review_kind!=="普通候选"''')
    code=replace(code,'+" 框（去重前）":""),1)', '''+" 框（去重前）":"")+(a.value.tsr_tracks?" · 跨帧关联 "+o(a.value.tsr_tracks.linked)+" 组，推荐 "+o(a.value.tsr_tracks.suggested_frames)+" 张":""),1)''')
    (BASE/"tracked.mjs").write_text(code)
    print(pin["policy"],pin["route"]["code"])


def install():
    assert not PIN.exists() and SDK.read_bytes()==(BASE/"before.py").read_bytes()
    assert VIEW.read_bytes()==(BASE/"before.html").read_bytes()
    pin=json.loads((BASE/"fast.json").read_bytes())
    assert all(sha(TOOLS/k)==v for k,v in pin["files"].items())
    assert (BASE/"smoke.log").read_text().strip().endswith("PASS")
    view="Tracked-"+sha(BASE/"tracked.mjs")[:12]+".js"
    shutil.copy2(BASE/"tracked.mjs",PANEL/"v2/assets"/view)
    (BASE/"next.html").write_text(replace(VIEW.read_text(),"Switch-e08d75734e8f.js",view))
    shutil.copy2(BASE/"fast.py",BASE/"next.py")
    shutil.copy2(BASE/"fast.json",PIN)
    os.replace(BASE/"next.py",SDK)
    os.replace(BASE/"next.html",VIEW)
    print("installed",pin["policy"],view)


if __name__=="__main__":
    if not __debug__:raise RuntimeError("requires checks enabled")
    check()
    {"stage":stage,"install":install}[sys.argv[1]]()
