"""Publish a reviewed-search package only after real, uncached regression."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

import bump_guard as guard
import bump_review_dispatch as dispatch

WORKER_LOCK = Path("/data/render_hybrid/.objtask.lock")


def reuse_regression(root, profile):
    import check_bump_reviews as reviews
    import frame_screen as fs
    import bump_stream
    from collections import Counter
    cases = reviews.development_cases(root/reviews.DEVELOPMENT)
    truth = {key:y for _,key,y,_ in cases}
    cfg = dict(mode="object",group="isolated",directory="replay",project="",stride=1,
               labels=[dispatch.BUMP],reuse_tags=True,limit=0,expand=True,confidence=.35,
               per_second=False,incremental=False,goals={})
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for row in guard.read(root/reviews.DEVELOPMENT/"rows.json"):
            if row["sha256"] in truth:
                fs.frame_tags.review(folder,reviews.DEVELOPMENT,cfg,row,
                    dict(slot=0,decision="yes" if truth[row["sha256"]] else "no",revision=0))
        status = dict(state="running",scanned=0,matched=0,unreadable=0,duplicates=0)
        bump_stream.enable_installed_router(cfg)
        with patch.object(fs,"ROOT",folder), patch.object(fs,"inputs",lambda _:iter(r[0] for r in cases)):
            fs._screen(folder,cfg,status,None)
        guard.verify_config(cfg,profile)
        actual = Counter(r["sha256"] for r in guard.read(folder/"rows.json"))
        if (actual != Counter(k for k,v in truth.items() if v) or status.get("reused")!=64
                or status.get("inference_skipped")!=64 or status["unreadable"] or status["scanned"]!=74
                or status["schedule_stats"].get("router_frames")!=10):
            raise ValueError("复用开关改变专用路由或候选集合")


def regress(profile, scratch):
    sys.path.insert(0,str(Path(profile["root"])/"candidate/tools"))
    import check_bump_reviews as reviews
    dispatch.preflight(profile)
    frozen = scratch/"replay"
    reviews.freeze(guard.ROOT,frozen)
    report = {str(k):v for k,v in reviews.evaluate(guard.ROOT,frozen).items()}
    guard.validate_results(report)
    reuse_regression(guard.ROOT,profile)
    dispatch.preflight(profile)
    guard.save(scratch/"passed.json",report)


def seal(profile, report, binding):
    guard.validate_results(report)
    if binding["release"]["build"] != profile["build"] or set(binding["files"]) != set(report):
        raise ValueError("回放构建或批次不一致")
    receipt = dict(identity=guard.identity(profile),report=report,binding=binding,
                   reuse_verified=True,created=time.time())
    raw = json.dumps(receipt,ensure_ascii=False,allow_nan=False).encode()
    pin = dict(guard.identity(profile),gate=guard.sha(raw))
    folder = Path(pin["root"])/"gates"/pin["gate"]
    folder.mkdir(parents=True,exist_ok=False)
    guard.save(folder/"receipt.json",receipt)
    guard.save(folder/"state.json",dict(gate=pin["gate"],phase="pending",since=time.time()))
    guard.gate(pin)
    return pin


def publish(profile):
    import fcntl
    # Never queue regression on top of an active scan or switch under its worker.
    with WORKER_LOCK.open("a") as gpu, \
            guard.exclusive(guard.PIN.with_suffix(".lock")):
        fcntl.flock(gpu,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if any(guard.read(f)["state"] in ("running","queued","paused")
               for f in guard.ROOT.glob("*/status.json")):
            raise RuntimeError("存在未完结扫描，推迟发布")
        root = Path(profile["root"])
        raw = (root/"review.env").read_bytes()
        if guard.sha(raw)!=profile["env_sha256"]:
            raise ValueError("复核环境变化")
        env = {k:v for k,v in os.environ.items() if not k.startswith(
            ("PERCEPTION_", "FRAME_", "UE5_", "PYTHON"))}
        env.update(line.split("=",1) for line in raw.decode().splitlines() if line)
        if env["PERCEPTION_CHANNEL"]!="candidate" or env["PERCEPTION_BUILD"]!=profile["build"]:
            raise ValueError("仅适用于人工复核通道")
        scratch = Path(tempfile.mkdtemp(prefix="regress-",dir=root))
        guard.save(scratch/"profile.json",profile)
        subprocess.run(["/opt/ad_mining/venv/bin/python","-B",str(Path(__file__).resolve()),str(scratch/"profile.json"),
                        "--regress"],env=env,cwd=root,check=True,timeout=7200)
        pin = seal(profile,guard.read(scratch/"passed.json"),guard.read(scratch/"replay/binding.json"))
        with guard.exclusive(guard.PANEL/"release_versions.json.lock"):
            versions = guard.PANEL/"release_versions.json"
            old = guard.read(versions)
            updated = dict(old,bump_review_runtime=dict(scope="frame-clean/manual-review",
                           **{k:v for k,v in pin.items() if k not in ("root","env_sha256","gate")}))
            updated["versions"] = dict(old["versions"],bump_review=pin["head"].split("bump-head-")[-1])
            guard.save(versions,updated,public=True)
            try:
                guard.save(guard.PIN,pin)
            except BaseException:
                guard.save(versions,old,public=True)
                raise
        print("三批和复用回归通过，等待首个真实业务任务验收",pin["gate"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile",type=Path)
    parser.add_argument("--regress",action="store_true",help=argparse.SUPPRESS)
    args=parser.parse_args()
    profile=guard.read(args.profile)
    if args.regress:
        regress(profile,args.profile.parent)
    else:
        publish(profile)
