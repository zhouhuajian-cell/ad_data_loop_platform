"""Compatibility bridge for panels pinned to a pre-V5.6 perception SDK.

Only the two review actions and feedback metadata cross the version boundary.
Do not import the candidate SDK in the long-lived production interpreter.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

CONFIG=Path(__file__).with_name("scene_panel.json")
SLOTS=threading.BoundedSemaphore(2)


def invoke(body,root):
    config=json.loads(CONFIG.read_bytes())
    env={k:v for k,v in os.environ.items() if not k.startswith(
        ("PERCEPTION_","UE5_","FRAME_","PYTHON","SCENE_","CLIP_FLOW_"))}
    env.update(CLIP_FLOW_DIR=str(root),OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1",HF_HUB_OFFLINE="1",TOKENIZERS_PARALLELISM="false",
               SCENE_HUB_REGISTRY=config["registry"],SCENE_HUB_SHA256=config["pin"])
    if not SLOTS.acquire(False):
        raise ValueError("场景查询正在处理，请稍后重试")
    try:
        p=subprocess.run([config["python"],"-IB",str(Path(__file__).resolve())],
                         input=json.dumps(body).encode(),env=env,cwd=config["release"],
                         stdout=subprocess.PIPE,timeout=420)
        if p.returncode:
            raise RuntimeError("场景查询服务不可用，请检查版本")
        result=json.loads(p.stdout)
        if not result.get("ok"):
            raise ValueError(result.get("error","场景查询失败"))
        return result
    finally:
        SLOTS.release()


def detail(result,uid,root):
    ev=result.get("evidence")
    if uid and ev and ev.get("source_hash") and "event_types" not in ev:
        data=invoke(dict(action="event_metadata",uid=uid,source=ev["source_hash"]),root)
        ev.update(event_types=data["types"],event_feedback=data["feedback"])
    return result


def dispatch(body):
    import clip_flow
    import model_feedback
    import scene_search
    from perception_scenarios import TITLES
    action=body.get("action")
    if action=="event_metadata":
        uid=clip_flow.ids_checked([body["uid"]])[0]
        feedback=model_feedback.visible(clip_flow.ROOT,uid,"event").get(body["source"],{})
        return dict(ok=True,types=TITLES,feedback=feedback)
    if action=="learn_event":
        uid=clip_flow.ids_checked(body.get("ids"))[0]
        ids,videos,frames=scene_search.reserved(clip_flow.ROOT)
        with clip_flow.db() as db:
            row=db.execute("""SELECT c.video,e.evidence FROM clips c JOIN evidence_records e USING(id)
                            WHERE c.active=1 AND c.id=? AND c.src_hash=e.source_hash""",(uid,)).fetchone()
        if not row or uid in ids or scene_search.digest(row["video"]) in videos or any(
                f.get("source_sha256") in frames for f in
                scene_search.mining._unpack(row["evidence"])["detection"]["frames"]):
            raise ValueError("来源不可用或属于冻结验证集，禁止回流")
        return clip_flow.act(body)
    if action=="tsr_frame":
        import tsr_mining
        if not json.loads(CONFIG.read_bytes()).get("tsr_frames"):
            raise ValueError("标牌专项尚未启用，禁止降级")
        os.environ["FRAME_SCREEN_DIR"]=str(clip_flow.ROOT.parent/"frame_screen")
        import frame_screen
        request=body["request"]
        if request.get("action")=="search":
            labels=request.get("labels") or []
            name=request.get("target") or (labels[0] if isinstance(labels,list) and len(labels)==1 else "")
            if request.get("mode")!="object" or not tsr_mining.is_sign(name):
                raise ValueError("仅允许标牌检索")
        elif request.get("action") in ("resume","continue_remaining"):
            cfg=frame_screen.load(frame_screen.job(request["id"])/"config.json")
            if not cfg.get("tsr_hub"):
                raise ValueError("仅允许原版本标牌任务续扫")
        else:
            raise ValueError("无效标牌操作")
        launcher=Path(__file__).resolve().parents[1]/"tools"/"mining_queue.py"
        if not os.access(launcher,os.X_OK):
            raise RuntimeError("统一挖掘队列不可用")
        frame_screen.PYTHON=str(launcher)
        return dict(ok=True,job=frame_screen.command(request))
    if action!="mine_scene":
        raise ValueError("仅允许场景查询和人工反馈")
    result=clip_flow.act(body)
    if "job_action" in body:
        if any(not x.get("review_only") for x in result.get("tasks",[result.get("task",{})])):
            raise ValueError("任务不是复核模式")
        return result
    if not result.get("review_only") or any(x.get("training_eligible") is not False for x in result["items"]):
        raise ValueError("候选策略不匹配")
    return result


if __name__=="__main__":
    os.nice(12)
    config=json.loads(CONFIG.read_bytes())
    request=json.load(sys.stdin)
    inner=request.get("request",{}) if request.get("action")=="tsr_frame" else {}
    if inner.get("action") in ("resume","continue_remaining"):
        pin=config.get("frame_job_pins",{}).get(str(inner.get("id","")))
        if pin:
            config=dict(config,release=pin["release"],files=pin["files"])
    tools=Path(config["release"])/"tools"
    sys.path.insert(0,str(tools))
    try:
        for name,sha in config["files"].items():
            if hashlib.sha256((tools/name).read_bytes()).hexdigest()!=sha:
                raise ValueError("场景组件版本已变化")
        answer=dispatch(request)
    except (ValueError,RuntimeError) as exc:
        answer=dict(ok=False,error=str(exc)[:180])
    print(json.dumps(answer,allow_nan=False))
