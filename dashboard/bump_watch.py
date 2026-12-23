"""Observe real cleaning jobs. Never schedule work or change a job."""
import json
import time
import urllib.request

import bump_guard as guard

STATUS = guard.PANEL/"static"/"bump-quality.json"
CACHE = guard.ROOT.parent/"bump-watch"/"observations.json"


def api(query):
    with urllib.request.urlopen("http://127.0.0.1:8010/api/"+query,timeout=6) as response:
        out = json.load(response)
    if not out.get("ok"):
        raise ValueError("业务接口不可用")
    return out


def inspect_release(profile, folder, state, now):
    if state["phase"]!="checking":
        return
    try:
        runtime = api("platform/versions")["bump_review_runtime"]
        if any(runtime.get(k)!=profile[k] for k in guard.FIELDS[2:]):
            raise ValueError("版本页与发布清单不一致")
        job = api("frame-screen?id="+state["job"])["job"]
        if job["id"]!=state["job"]:
            raise ValueError("业务接口任务不一致")
        if (job["state"]=="paused" or job.get("stopping") or
                (job.get("resumable") and job["state"] in ("review","stopped"))):
            return
        if job.get("resuming") and job["state"] in ("queued","running"):
            return
        if job["state"] in ("queued","running") and now-state["started"]<600:
            if job.get("schedule_stats",{}).get("frames",0)<6 and job["scanned"]<100:
                return
        result = guard.evidence(job,profile,guard.ROOT/job["id"])
        if not result["classified"]:
            if job["state"]=="running":
                return  # No fresh local hit yet. Never count a reused label as head inference.
            raise ValueError("验收任务未产生可核验的专项分类器输出")
        state.update(phase="accepted",evidence=result)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        if isinstance(exc,OSError) and now-state["started"]<120:
            return
        state.update(phase="blocked",reason=str(exc)[:200])
    guard.save(folder/"state.json",state)


def observe(profile, folder, state, history, now):
    alerts = []
    jobs = {}
    if state["phase"]=="blocked":
        alerts.append(dict(job=state.get("job"),message="发布验收失败，已禁止新扫描："+state["reason"]))
    for path in guard.ROOT.glob("*/status.json"):
        try:
            job = guard.read(path)
            modified=path.stat().st_mtime
        except FileNotFoundError:
            continue
        key = path.parent.name
        cfg = job.get("config",{})
        if cfg.get("mode")!="object" or "减速带" not in cfg.get("labels",[]):
            continue
        if job["state"] not in ("queued","running","failed","review","ready","empty","stopped"):
            continue
        if job["state"] not in ("queued","running"):
            if job.get("created",0)<state["since"] and key!=state.get("job"):
                continue
            for name in ("approved.json","excluded.json"):
                review=path.with_name(name)
                if review.exists():
                    modified=max(modified,review.stat().st_mtime)
            if now-modified>86400:
                continue
        def count(name):
            f=path.with_name(name+".json")
            return len(guard.read(f)) if f.exists() else 0
        warnings,history[key]=guard.quality(job,history.get(key,{}),now,count("approved"),count("excluded"))
        stats=job.get("schedule_stats",{})
        if job["state"]=="running" and job["scanned"] and not job.get("resuming"):
            try:
                guard.verify_config(cfg,profile)
                if guard.standalone(cfg) and cfg.get("source_format")=="MP4":
                    frames=stats.get("frames",0)
                    fresh=job["scanned"]-job["unreadable"]-job.get("inference_skipped",0)
                    if stats.get("router_frames",0)!=frames or (not job.get("resume_count") and fresh!=frames):
                        raise ValueError("专用路由覆盖异常")
                    if (not job.get("resume_count") and frames>=6 and key==state.get("job")
                            and state["phase"]=="accepted"):
                        guard.evidence(job,profile,path.parent)
            except (KeyError,ValueError) as exc:
                warnings.append("运行版本或检测证据异常："+str(exc))
                if state["phase"]!="blocked":
                    state.update(phase="blocked",job=key,reason=str(exc))
                    guard.save(folder/"state.json",state)
        if job["state"] in ("queued","running") or warnings:
            jobs[key]=dict(scanned=job["scanned"],matched=job["matched"],
                           routed=stats.get("router_frames",0),state=job["state"])
        alerts.extend(dict(job=key,message=w) for w in warnings)
    return dict(updated=now,phase=state["phase"],build=profile["build"],jobs=jobs,alerts=alerts)


def tick():
    now=time.time()
    history=guard.read(CACHE) if CACHE.exists() else {}
    try:
        profile=guard.read(guard.PIN)
        runtime=guard.read(guard.PANEL/"release_versions.json")["bump_review_runtime"]
        if any(runtime.get(k)!=profile[k] for k in guard.FIELDS[2:]):
            raise ValueError("平台登记与实际版本不一致")
        folder,state=guard.gate(profile,monitor=True)
        inspect_release(profile,folder,state,now)
        result=observe(profile,folder,state,history,now)
    except Exception as exc:
        result=dict(updated=now,phase="blocked",jobs={},alerts=[
            dict(job=None,message="复核监控异常："+type(exc).__name__)])
        print(repr(exc),flush=True)
    previous=guard.read(STATUS) if STATUS.exists() else {}
    if previous.get("alerts")!=result["alerts"] or previous.get("phase")!=result["phase"]:
        print(json.dumps(result,ensure_ascii=False),flush=True)
    guard.save(CACHE,history)
    guard.save(STATUS,result,public=True)


if __name__=="__main__":
    while True:
        tick()
        time.sleep(30)
