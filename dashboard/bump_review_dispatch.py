"""Run manual speed-bump searches under a pinned review release.

Keep the panel's Python module cache and the worker's release separate.
All other requests, including review and delivery, use the panel's API.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

BUMP = "减速带"
PROFILE = Path(__file__).with_name("bump_review_pin.json")
ROAD = PROFILE.with_name("road_review_pin.json")
ROAD_LABELS = {"锥桶","路桩",BUMP}


def road_profile(body,screen):
    """New object searches opt in by label. Resumes always follow the stored build."""
    action=body.get("action")
    if action not in ("search","resume","continue_remaining"):
        return None
    cfg=body if action=="search" else screen.load(screen.job(body["id"])/"config.json")
    if (cfg.get("mode")!="object" or cfg.get("target") or cfg.get("paint_trial")
            or not ROAD_LABELS.intersection(cfg.get("labels") or [])):
        return None
    meta=ROAD.with_name("release_versions.json")
    runtime=json.loads(meta.read_bytes()).get("road_mining_runtime") if meta.is_file() else None
    if not runtime and not ROAD.exists():
        return None
    if not runtime or not ROAD.is_file():
        raise RuntimeError("道路目标版本登记不完整，禁止降级")
    profile=json.loads(ROAD.read_bytes())
    if runtime["build"]!=profile["build"]:
        raise RuntimeError("道路目标版本不一致")
    if action!="search" and (cfg.get("perception_release") or {}).get("build")!=profile["build"]:
        return None
    if BUMP not in cfg["labels"] and not cfg.get("expand",True):
        return None
    return profile


def applies(body, screen):
    action = body.get("action")
    if action == "search":
        cfg = body
    elif action in ("resume", "continue_remaining"):
        folder = screen.job(body.get("id"))
        cfg = screen.load(folder/"config.json")
    else:
        return False
    if cfg.get("mode") != "object":
        return False
    target = str(cfg.get("target") or "").strip()
    return target == BUMP if target else BUMP in (cfg.get("labels") or [])


def launch(body, profile):
    base = Path(profile["root"])
    raw = (base/"review.env").read_bytes()
    if hashlib.sha256(raw).hexdigest() != profile["env_sha256"]:
        raise RuntimeError("减速带复核配置已变化，禁止降级")
    env = {k:v for k,v in os.environ.items() if not k.startswith(
        ("PERCEPTION_", "FRAME_", "UE5_", "PYTHON"))}
    env.update(line.split("=",1) for line in raw.decode().splitlines() if line)
    if env["PERCEPTION_BUILD"] != profile["build"] or env["PERCEPTION_CHANNEL"] != "candidate":
        raise RuntimeError("复核服务版本不匹配")
    # Test environments use a temporary review store.
    if os.getenv("FRAME_SCREEN_DIR"):
        env["FRAME_SCREEN_DIR"] = os.environ["FRAME_SCREEN_DIR"]
    result = subprocess.run(
        ["/opt/ad_mining/venv/bin/python","-B",str(Path(__file__).resolve()),str(base/"candidate/tools")],
        input=json.dumps(dict(body=body,profile=profile)).encode(),env=env,cwd=base,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90,check=True)
    response = json.loads(result.stdout)
    if "error" in response:
        raise ValueError(response["error"])
    return response["job"]


def frame_learning(screen, body):
    """Only observed full-frame decisions, independent of export and scan state."""
    import fcntl
    import time
    from perception_feedback import decisions, record
    folder=screen.job(body.get("id"))
    with (folder/"review.lock").open("a") as lock:
        writing=body["action"]=="review_frame"
        fcntl.flock(lock,fcntl.LOCK_EX if writing else fcntl.LOCK_SH)
        status=screen.status(folder)
        cfg=status["config"]
        if (cfg.get("mode")!="object" or cfg.get("target") or cfg.get("validation_only")
                or cfg.get("paint_trial") or not cfg.get("labels")):
            raise ValueError("此任务不支持整帧学习")
        if writing:
            if status["state"] not in ("running","paused","review","failed","stopped"):
                raise ValueError("当前任务不可修改")
            label=body.get("label")
            if label not in cfg["labels"]:
                raise ValueError("仅允许复核本任务的物体类别")
            # Published rows can be re-sorted on completion. Never bind by page or position.
            row=next((r for r in screen.load(folder/"rows.json") if r["sha256"]==body.get("sha256")),None)
            if not row:
                raise ValueError("候选已变化，请刷新")
            screen.verified_source(row)
            record(screen.ROOT,folder.name,row,label,body.get("decision"),body.get("revision"))
        votes=decisions(screen.ROOT,folder.name)
    current={(v["sha"],v["label"]):v["answer"] for v in votes if v["answer"]}
    result=dict(id=folder.name,reviewed=len({k[0] for k in current}),labels=len(current),
                included=None,online=False)
    if writing:
        result["learning"]={v["label"]:dict(answer=v["answer"],revision=v["revision"])
                            for v in votes if v["sha"]==row["sha256"]}
    work=screen.ROOT.parent/"perception-shadow-53"
    try:
        report=screen.load(work/"shadow.json")
        version=report["id"]
        if report["mode"]!="shadow" or len(version)!=64 or not all(c in "0123456789abcdef" for c in version):
            return result
        included=0
        if current:
            inventory=screen.load(work/version/"inventory.json")
            included=sum(current.get((r["sha256"],k))==("yes" if v else "no")
                         for r in inventory if r["split"]=="train" and r.get("origin")=="human"
                         for k,v in r["truth"].items())
        result.update(included=included,version=version,online=time.time()-(work/"last-success").stat().st_mtime<180)
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return result


def pinned_sign_request(screen,body):
    """Bridge panels with an older frame SDK. Old scans stay on their recorded worker."""
    if body.get("action")=="search":
        if body.get("mode")!="object":
            return False
        labels=body.get("labels") or []
        name=body.get("target") or (labels[0] if isinstance(labels,list) and len(labels)==1 else "")
        if not name:
            return False
    else:
        cfg=screen.load(screen.job(body["id"])/"config.json")
        return bool(cfg.get("tsr_hub"))
    config=Path(__file__).with_name("scene_panel.json")
    if not config.is_file():
        return False
    settings=json.loads(config.read_bytes())
    if not settings.get("tsr_frames"):
        return False
    import importlib.util
    path=Path(settings["release"])/"tools"/"tsr_mining.py"
    if hashlib.sha256(path.read_bytes()).hexdigest()!=settings["files"].get(path.name):
        raise RuntimeError("TSR 模型路由摘要不匹配")
    spec=importlib.util.spec_from_file_location("pinned_tsr",path)
    router=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(router)
    return router.is_sign(name)


def scheduled_command(screen,body):
    if body.get("action")=="tsr_label":
        import tsr_label
        return tsr_label.command(screen.job(body.get("id")),body)
    if "sort" in body and body.get("action") in ("approve_page","review","learn_frame","learn_boxes","tag_frame","tag_hit"):
        import frame_results
        return frame_results.command(screen,body)
    if body.get("action") in ("selection_keys","export_selection"):
        import frame_delivery
        return frame_delivery.handle(screen,body)
    if body.get("action") in ("review_frame","frame_learning_status"):
        return frame_learning(screen,body)
    # The launcher execs the unmodified worker under its original interpreter.
    # It must cover the normal panel and the separately pinned review process.
    if body.get("action") in ("search","resume","continue_remaining"):
        launcher=Path(__file__).resolve().parents[1]/"tools"/"mining_queue.py"
        if not os.access(launcher,os.X_OK):
            raise RuntimeError("统一挖掘调度不可用，禁止绕过队列")
        if pinned_sign_request(screen,body):
            import scene_panel
            return scene_panel.invoke(dict(action="tsr_frame",request=body),screen.ROOT.parent/"clip_flow")["job"]
        screen.PYTHON=str(launcher)
    return screen.command(body)


def endpoint(handler, screen):
    try:
        if int(handler.headers.get("Content-Length") or 0) > 7500000:
            raise ValueError("请求过大")
        body = handler._body()
        from contextlib import nullcontext
        from screen_project_removal import submission
        creating=body.get("action") in ("search","continue_remaining","resume")
        with (submission(screen.ROOT) if creating else nullcontext()):
            road=road_profile(body,screen)
            if road:
                state=launch(body,road)
            elif applies(body,screen):
                if PROFILE.is_file():
                    state = launch(body,json.loads(PROFILE.read_bytes()))
                else:
                    raise RuntimeError("缺少减速带复核版本配置，禁止使用旧版扫描")
            else:
                state = scheduled_command(screen,body)
            if (body.get("action")=="search" and body.get("mode")=="object"
                    and type(body.get("tsr_switch")) is bool and state.get("id")):
                try:
                    screen.dump(screen.job(state["id"])/"search-options.json",
                                dict(job=state["id"],tsr_switch=body["tsr_switch"]))
                except OSError:
                    # The worker has already started. Do not trigger duplicate submissions.
                    import traceback
                    traceback.print_exc()
        return handler._send(200,dict(ok=True,job=state))
    except Exception as exc:
        return handler._send(400,dict(ok=False,error=str(exc)[:200]))


def preflight(profile):
    import perception_pipeline as core
    import bump_stream, bump_router, bump_region, bump_classifier
    from check_perception_release import verify
    report = verify(require_models=True,probe=True)
    specialist = core.manifest()["specialists"]
    actual = dict(build=report["build"],router=bump_router.VERSION,stream=bump_stream.VERSION,
                  fusion=bump_region.VERSION,head=bump_classifier.VERSION,
                  router_sha256=specialist["router"]["sha256"],head_sha256=specialist["bump_head"]["sha256"])
    if any(profile.get(k)!=v for k,v in actual.items()):
        raise RuntimeError("减速带路由、融合或专项模型版本不一致")
    if not bump_classifier.configured() or os.environ.get("UE5_BUMP_STREAM")!="1":
        raise RuntimeError("减速带复核未启用")


def dispatch(body, profile):
    import bump_guard as guard
    import frame_screen as screen
    road=road_profile(body,screen)
    file=ROAD if road else PROFILE
    if road and road!=profile:
        raise ValueError("道路目标复核策略不匹配")
    bump=applies(body,screen)
    if not road and not bump:
        raise ValueError("非减速带复核请求")
    if body["action"] != "search":
        cfg = screen.load(screen.job(body["id"])/"config.json")
        if (bump and not cfg.get("bump_lock")) or cfg.get("perception_release",{}).get("build") != profile["build"]:
            raise ValueError("旧任务没有相同版本的减速带断点，请保留复核记录并新建全量扫描")
        if bump:
            guard.verify_config(cfg,profile)
    else:
        if body.get("target"):
            from perception_engine import SCENES
            if body.get("exclude") or (body.get("condition") and body["condition"] not in SCENES):
                raise ValueError("该条件不支持专用减速带复核，请使用减速带类别和已支持的场景")
        body = dict(body,expand=True)
    with guard.exclusive(file.with_suffix(".lock")):
        if guard.read(file)!=profile:
            raise ValueError("发布版本已切换，请重新加载任务")
        folder,state = guard.gate(profile)
        runtime = guard.read(file.with_name("release_versions.json"))["road_mining_runtime" if road else "bump_review_runtime"]
        if any(runtime.get(k)!=profile[k] for k in guard.FIELDS[2:]):
            raise ValueError("平台登记版本与扫描组件不一致")
        import time
        heartbeat = guard.read(file.parent/"static"/("road-quality.json" if road else "bump-quality.json"))
        if (heartbeat.get("build")!=profile["build"] or heartbeat.get("phase")=="blocked"
                or not 0<=time.time()-heartbeat["updated"]<120):
            raise ValueError("减速带监控未就绪或版本不一致，禁止扫描")
        if state["phase"]=="checking" and not (
                body["action"]=="resume" and body.get("id")==state.get("job")):
            raise ValueError("新版本正在进行首次业务验收，请稍后重试")
        if state["phase"]=="pending":
            source = screen.projects().get(body.get("group"),body)
            if (body["action"]!="search" or not source.get("directory") or
                    not body.get("reuse_tags",True) or body.get("labels")!=[BUMP] or
                    body.get("per_second","stride" not in body) or body.get("stride")!=1
                    or body.get("incremental") or body.get("limit") or body.get("goals")):
                raise ValueError("首次业务验收需开启复用，选择减速带单类目录视频逐帧全量扫描")
        preflight(profile)
        if road:
            import perception_pipeline as core
            import road_feedback
            if (not road_feedback.configured() or runtime["version"]!=road_feedback.VERSION or
                    runtime["feedback_sha256"]!=core.manifest()["specialists"]["road_feedback"]["sha256"]):
                raise RuntimeError("道路目标分类器版本或权重不一致")
        os.environ["UE5_BUMP_EXPECTED"] = json.dumps(profile)
        os.environ["UE5_BUMP_PIN"] = str(file)
        job = scheduled_command(screen,body)
        if state["phase"]=="pending":
            state.update(phase="checking",job=job["id"],started=job["created"])
            guard.save(folder/"state.json",state)
        return job


if __name__ == "__main__":
    sys.path.insert(0,sys.argv[1])
    try:
        result = dict(job=dispatch(**json.load(sys.stdin)))
    except Exception as exc:
        result = dict(error=str(exc)[:200])
    print(json.dumps(result))
