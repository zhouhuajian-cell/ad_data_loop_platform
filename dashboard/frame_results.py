"""Ordered result views for all frame workers, including pinned old releases."""
from collections import Counter
from contextlib import closing
import sqlite3
import threading
import struct
import time

import mining_order as ordering

_pending=set()
_backoff={}
_lock=threading.Lock()


def _fill(refs):
    """Low concurrency metadata reads only. Do not retain scene pixels or call the GPU."""
    try:
        import source_frames
        reader=source_frames.reader()
        import vin_reader
        with closing(sqlite3.connect(ordering.CACHE,timeout=10)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS timeline(path TEXT,stamp TEXT,times BLOB,PRIMARY KEY(path,stamp))")
            for src,stamp in refs:
                try:
                    if reader.version(src)!=stamp:
                        raise ValueError("stale video")
                    frames=vin_reader.index(src,stamp)
                    blob=struct.pack("<%dQ"%len(frames),*(f.ns for f in frames))
                    with db:
                        db.execute("INSERT OR IGNORE INTO timeline VALUES (?,?,?)",(src,stamp,blob))
                except (OSError,ValueError,sqlite3.Error):
                    _backoff[src,stamp]=time.monotonic()+300
    finally:
        with _lock:
            _pending.clear()


def detail(screen,d,page,label,order):
    from perception_feedback import decisions
    ordering.validate(order)
    state=screen.status(d)
    if not (d/"approved.json").exists():
        return state
    rows=screen.load(d/"rows.json")
    if __package__:
        from .fine35 import attach
    else:
        from fine35 import attach
    attach(d,state,rows,label)
    classes=state["fine35"]["classes"] if state.get("fine35") else state["config"].get("labels") or []
    counts=Counter(dict.fromkeys(classes,0))
    if state.get("fine35"):
        counts["待细分"]=0
    for r in rows:
        hit_labels={h["label"] for h in r["hits"]}
        if len(hit_labels)>1:
            hit_labels.difference_update(("OTHER","Other"))
        counts.update(hit_labels)
    if state.get("faces") and state["faces"]["section"]:
        counts[state["faces"]["section"]]=len(rows)
    if label and label not in counts:
        raise ValueError("无效的目标类别")
    if state.get("fine35") and label=="Other":
        rows=[r for r in rows if all(h["label"]=="Other" for h in r["hits"])]
    clock=ordering.Timeline()
    items=ordering.frames(rows,order,label,clock)
    if clock.missing:
        with _lock:
            if not _pending:
                _pending.update(k for k in clock.missing if _backoff.get(k,0)<=time.monotonic())
                if _pending:
                    threading.Thread(target=_fill,args=(sorted(_pending),),daemon=True).start()
    state.update(label_counts=dict(counts),filtered=len(items),filter_label=label,sort=order,
                 pending_clocks=len(clock.missing))
    start=(max(1,int(page))-1)*15
    state["previous_image"]=items[start-1]["sha256"] if 0<start<=len(items) else None
    state["next_images"]=[r["sha256"] for r in items[start+15:start+45]]
    approved=set(screen.load(d/"approved.json"))
    excluded=set(screen.load(d/"excluded.json")) if (d/"excluded.json").exists() else set()
    state.update(confirmed=len(approved),excluded=len(excluded),rows=[
        dict(r,decision="yes" if r["sha256"] in approved else "no" if r["sha256"] in excluded else "")
        for r in items[start:start+15]])
    screen.frame_tags.decorate(screen.ROOT,d.name,state["config"],state["rows"])
    votes={}
    for v in decisions(screen.ROOT,d.name):
        votes.setdefault(v["sha"],{})[v["label"]]=dict(answer=v["answer"],revision=v["revision"])
    annotations={}
    if (screen.ROOT/"model-feedback.sqlite3").exists():
        from model_feedback import visible
        annotations=visible(screen.ROOT,d.name,"box")
    for r in state["rows"]:
        r.update(learning=votes.get(r["sha256"],{}),box_feedback=annotations.get(r["sha256"],{}))
    return state


def endpoint(handler,screen,query):
    try:
        d=screen.job(query["id"][0])
        if "tsr_labels" in query:
            import tsr_label
            return tsr_label.export_labels(handler,d)
        if "tsr_image" in query:
            import tsr_label
            return tsr_label.image(handler,screen,d,query["tsr_image"][0])
        job=detail(screen,d,query.get("page",[1])[0],query.get("filter_label",[""])[0],query["sort"][0])
        return handler._send(200,dict(ok=True,job=job))
    except (ValueError,OSError,KeyError,sqlite3.Error) as exc:
        return handler._send(400,dict(ok=False,error=str(exc)[:160]))


def command(screen,body):
    import fcntl
    order=ordering.validate(body["sort"])
    d=screen.job(body["id"])
    args=screen,d,body.get("page",1),body.get("filter_label",""),order
    if (d/"face-review.json").is_file() and body.get("filter_label") in ("Other·背面","非交通牌","待核实"):
        raise ValueError("此分组仅供核对，不允许整帧交付或排除")
    if body["action"]=="approve_page":
        with (d/"review.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            current=detail(*args)
            cfg=current["config"]
            if current["state"] not in ("review","failed") or cfg.get("paint_trial") or cfg.get("validation_only"):
                raise ValueError("当前任务不可修改")
            keys=[r["sha256"] for r in current["rows"] if not r["decision"] and not screen.sign_review_pending(r)]
            if not keys or body.get("pending")!=keys:
                raise ValueError("本页复核状态已变化，请刷新后重试")
            approved=screen.load(d/"approved.json")
            screen.dump(d/"approved.json",sorted(set(approved).union(keys)))
    else:
        screen.command(body)
    return detail(*args)
