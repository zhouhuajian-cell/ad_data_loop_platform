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


def endpoint(handler, screen):
    try:
        if int(handler.headers.get("Content-Length") or 0) > 7500000:
            raise ValueError("请求过大")
        body = handler._body()
        if applies(body,screen):
            if PROFILE.is_file():
                state = launch(body,json.loads(PROFILE.read_bytes()))
            elif hasattr(screen,"bump_policy") and not os.getenv("UE5_REQUIRE_BUMP_REVIEW"):
                state = screen.command(body)
            else:
                raise RuntimeError("缺少减速带复核版本配置，禁止使用旧版扫描")
        else:
            state = screen.command(body)
        return handler._send(200,dict(ok=True,job=state))
    except Exception as exc:
        return handler._send(400,dict(ok=False,error=str(exc)[:200]))


def dispatch(body, profile):
    import frame_screen as screen
    import perception_pipeline as core
    import bump_stream, bump_router, bump_region, bump_classifier
    from check_perception_release import verify
    if not applies(body,screen):
        raise ValueError("非减速带复核请求")
    if body["action"] != "search":
        cfg = screen.load(screen.job(body["id"])/"config.json")
        if not cfg.get("bump_lock") or cfg.get("perception_release",{}).get("build") != profile["build"]:
            raise ValueError("旧任务没有相同版本的减速带断点，请保留复核记录并新建全量扫描")
    else:
        if body.get("target"):
            from perception_engine import SCENES
            if body.get("exclude") or (body.get("condition") and body["condition"] not in SCENES):
                raise ValueError("该条件不支持专用减速带复核，请使用减速带类别和已支持的场景")
        body = dict(body,expand=True)
    report = verify(require_models=True,probe=True)
    specialist = core.manifest()["specialists"]
    actual = dict(build=report["build"],router=bump_router.VERSION,stream=bump_stream.VERSION,
                  fusion=bump_region.VERSION,head=bump_classifier.VERSION,
                  router_sha256=specialist["router"]["sha256"],head_sha256=specialist["bump_head"]["sha256"])
    if any(profile.get(k)!=v for k,v in actual.items()):
        raise RuntimeError("减速带路由、融合或专项模型版本不一致")
    if not bump_classifier.configured() or os.environ.get("UE5_BUMP_STREAM")!="1":
        raise RuntimeError("减速带复核未启用")
    return screen.command(body)


if __name__ == "__main__":
    sys.path.insert(0,sys.argv[1])
    try:
        result = dict(job=dispatch(**json.load(sys.stdin)))
    except Exception as exc:
        result = dict(error=str(exc)[:200])
    print(json.dumps(result))
