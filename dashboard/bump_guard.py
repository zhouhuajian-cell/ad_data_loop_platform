"""Fail-closed release records and read-only checks for manual bump review."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time

PANEL = Path(__file__).resolve().parent
PIN = PANEL / "bump_review_pin.json"
ROOT = Path("/data/avsynth/state/frame_screen")
FIELDS = ("root","env_sha256","build","router","stream","fusion","head","router_sha256","head_sha256")
LOCK = {"bump_router":"router", "bump_stream":"stream", "bump_fusion":"fusion",
        "router_sha256":"router_sha256", "bump_head_sha256":"head_sha256"}


def read(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, data, public=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(json.dumps(data,ensure_ascii=False,allow_nan=False).encode())
            f.flush()
            os.fsync(f.fileno())
            if public:
                tmp.chmod(0o644)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    os.replace(tmp,path)


@contextlib.contextmanager
def exclusive(path):
    import fcntl
    with path.open("a") as f:
        fcntl.flock(f,fcntl.LOCK_EX)
        yield


def identity(profile):
    return {k:profile[k] for k in FIELDS}


def validate_results(report):
    if set(report) != {"74","97","210"}:
        raise ValueError("缺少减速带回归批次")
    for name, positives in (("74",65),("97",41),("210",1)):
        row = report[name]
        m = row["candidate"]
        if (row["total"] != int(name) or row["pending"] or not row["passed"]
                or row["lost_confirmed"] or m["tp"] != positives or m["fn"] or m["fp"]
                or m["precision"] != 1 or m["recall"] != 1):
            raise ValueError(name+" 张回归低于已验收版本")


def gate(profile,monitor=False):
    """Only regression evidence for this exact package can authorize startup."""
    if not profile.get("gate"):
        raise ValueError("缺少减速带回归凭据，禁止扫描")
    folder = Path(profile["root"])/"gates"/profile["gate"]
    raw = (folder/"receipt.json").read_bytes()
    receipt = json.loads(raw)
    if sha(raw) != profile["gate"] or receipt["identity"] != identity(profile):
        raise ValueError("回归凭据与当前版本不匹配")
    validate_results(receipt["report"])
    if not receipt["reuse_verified"]:
        raise ValueError("缺少标签复用回归")
    state = read(folder/"state.json")
    phases = ("pending","checking","accepted") + (("blocked",) if monitor else ())
    if state.get("gate") != profile["gate"] or state.get("phase") not in phases:
        raise ValueError("减速带发布未通过业务验收，禁止扫描")
    if state["phase"]=="accepted":
        evidence_record=state["evidence"]
        if (not evidence_record["classified"] or evidence_record["job"]!=state["job"]
                or any(evidence_record["lock"].get(k)!=profile[v] for k,v in LOCK.items())):
            raise ValueError("缺少有效的真实业务验收记录")
    return folder,state


def standalone(cfg):
    return bool(cfg.get("directory") and not cfg.get("project") and not cfg.get("target")
                and cfg.get("labels")==["减速带"] and not cfg.get("per_second")
                and cfg.get("stride",1)==1)


def verify_config(cfg, profile):
    lock = cfg.get("bump_lock") or {}
    release=cfg.get("perception_release")
    if (not isinstance(release,dict) or release.get("build") != profile["build"]
            or not all(cfg.get(k) and lock.get(k)==cfg[k] for k in
                       ("expand","road_evidence","fusion_preview","inference_service"))):
        raise ValueError("构建或融合配置不一致")
    for key,field in LOCK.items():
        if standalone(cfg) or field in ("fusion","head_sha256"):
            if cfg.get(key)!=profile[field] or lock.get(key)!=profile[field]:
                raise ValueError("专用版本不一致 "+key)
    if standalone(cfg) and (not lock.get("bump_resize") or lock["bump_resize"]!=cfg.get("bump_resize")):
        raise ValueError("视频预处理配置缺失或变化")


def evidence(job, profile, folder):
    """Require the live job API, persisted lock and per-frame counters to agree."""
    cfg = job["config"]
    if job["id"]!=folder.name or not standalone(cfg) or not cfg.get("reuse_tags"):
        raise ValueError("验收须为开启标签复用的逐帧目录任务")
    if job["state"] not in ("running","review","empty","ready"):
        raise ValueError("验收任务未正常运行")
    verify_config(cfg,profile)
    disk = read(folder/"config.json")
    verify_config(disk,profile)
    if cfg["bump_lock"]!=disk["bump_lock"]:
        raise ValueError("磁盘版本与业务接口不一致")
    stats = job.get("schedule_stats",{})
    frames = stats.get("frames",0)
    fresh = job["scanned"]-job["unreadable"]-job.get("inference_skipped",0)
    if (frames < 6 or stats.get("router_frames")!=frames or not stats.get("router_windows")
            or not stats.get("bump_windows") or not stats.get("bump_encoder_batches")
            or (not job.get("resume_count") and fresh != frames)):
        raise ValueError("真实任务专用路由或推理计数异常")
    rows = read(folder/"rows.json") if (folder/"rows.json").exists() else []
    if len(rows)<job.get("published",0):
        raise ValueError("已发布候选与磁盘不一致")
    local = [h for r in rows for h in r["hits"] if h.get("scale")=="local-rubber"
             and h.get("label")=="减速带" and not h.get("reused_from")]
    if any(h.get("bump_head")!=profile["head"] or not (0<=h.get("bump_margin",-1)<float("inf")) for h in local):
        raise ValueError("局部候选缺少专项分类器证据")
    return dict(job=job["id"],pid=job["pid"],scanned=job["scanned"],routed=frames,
                classified=len(local),lock=cfg["bump_lock"],checked_at=time.time())


def quality(job, previous, now, yes=0, no=0):
    """Do not infer precision from density. Only explicit reviews count."""
    n, hits = job["scanned"], job["matched"]
    active = job["state"]=="running"
    alerts = []
    points = previous.get("points",[]) if previous.get("pid")==job.get("pid") else []
    changed = previous.get("progress",now) if points and points[-1][0]==n else now
    if active and now-changed>300:
        alerts.append("超过 5 分钟没有扫描进度")
    if job["state"]=="failed":
        alerts.append("扫描进程失败，请检查任务日志")
    if n>=100 and job.get("unreadable",0)/n>.02:
        alerts.append("不可读帧超过 2%")
    if n>=20000 and not hits:
        alerts.append("已扫描两万帧仍无候选，请检查漏检")
    if yes+no>=10 and yes/(yes+no)<.85:
        alerts.append(f"人工复核确认率偏低，确认 {yes}，排除 {no}")
    # Historical reference: 97 candidates / 51,390 frames in the same group.
    if standalone(job["config"]) and job["config"].get("group")=="224ca8bb1b3342c0a64c90c6752428e6":
        hits=max(0,hits-job.get("reused",0))
        for start,count in [(0,0)]+points[:1]:
            if n-start>=1000 and hits-count>=8 and (hits-count)*51390>2*97*(n-start):
                alerts.append("候选密度超过同项目历史基准的两倍，请抽查标线误报")
                break
    if not points or n>points[-1][0]:
        points = [p for p in points if p[0]>=n-5000]+[[n,hits]]
    return alerts,dict(pid=job.get("pid"),points=points,progress=changed)
