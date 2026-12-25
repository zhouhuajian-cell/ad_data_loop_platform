"""Explicit, immutable frame selections. Never infer object truth from delivery."""
import fcntl
import json
import re
import time
import uuid
import zipfile


def candidates(screen,folder,cfg,label):
    if cfg.get("mode") not in ("image","object") or cfg.get("validation_only") or cfg.get("paint_trial"):
        raise ValueError("此任务不可交付")
    if label and label not in cfg.get("labels",[]):
        raise ValueError("无效类别")
    excluded=set(screen.load(folder/"excluded.json")) if (folder/"excluded.json").exists() else set()
    return {r["sha256"]:r for r in screen.load(folder/"rows.json")
            if r["sha256"] not in excluded and (not label or any(h["label"]==label for h in r["hits"]))}


def handle(screen,body):
    folder=screen.job(body.get("id"))
    with (folder/"review.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        cfg=screen.load(folder/"config.json")
        data=candidates(screen,folder,cfg,body.get("filter_label",""))
        if "sort" in body:
            import mining_order
            ordered=mining_order.frames(list(data.values()),body["sort"],body.get("filter_label",""))
            data={r["sha256"]:r for r in ordered}
        approved=set(screen.load(folder/"approved.json"))
        if body["action"]=="selection_keys":
            return dict(keys=[k for k in data if not body.get("confirmed") or k in approved])
        keys=body.get("keys")
        if (not isinstance(keys,list) or not keys or any(not isinstance(k,str) or k not in data for k in keys)
                or len(set(keys))!=len(keys)):
            raise ValueError("部分候选已变化或已排除，请重新选择")
        confirm=body.get("confirm") is True
        if "sort" in body:
            selected=set(keys)
            keys=[k for k in data if k in selected]
        if confirm and screen.status(folder)["state"] not in ("running","paused","review","failed","stopped"):
            raise ValueError("当前任务已锁定，不能新增确认")
        token=uuid.uuid4().hex
        target=folder/"selections"
        target.mkdir(exist_ok=True)
        screen.dump(target/(token+".json"),dict(keys=keys,created=time.time(),confirm=confirm))
        if confirm:
            screen.dump(folder/"approved.json",sorted(approved.union(keys)))
        return dict(token=token,count=len(keys))


def archive_rows(screen,folder,token):
    if not re.fullmatch("[0-9a-f]{32}",token):
        raise ValueError("无效的交付编号")
    with (folder/"review.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_SH)
        spec=screen.load(folder/"selections"/(token+".json"))
        cfg=screen.load(folder/"config.json")
        data=candidates(screen,folder,cfg,"")
        approved=set(screen.load(folder/"approved.json"))
        if not set(spec["keys"])<=data.keys() or spec["confirm"] and not set(spec["keys"])<=approved:
            raise ValueError("候选已变化或确认已撤销，请重新选择")
        rows=[data[k] for k in spec["keys"]]
        screen.frame_tags.decorate(screen.ROOT,folder.name,cfg,rows)
        for i,row in enumerate(rows,1):
            row["hits"]=[h for h in row["hits"] if h.get("review")!="no" and h.get("tag_state")!="rejected"]
            row["file"]="frames/%06d_%s.%s"%(i,row["sha256"][:12],row["ext"])
            row["delivery_confirmed"]=row["sha256"] in approved
        return dict(job=folder.name,selection=token,source=cfg,human_confirmed=spec["confirm"],
                    annotation_ground_truth=False,frames=rows)


def stream(screen,manifest,out):
    archive=zipfile.ZipFile(out,"w",allowZip64=True)
    try:
        for row in manifest["frames"]:
            archive.writestr(row["file"],screen.verified_source(row))
        archive.writestr("manifest.json",json.dumps(manifest,ensure_ascii=False,indent=2).encode())
    except Exception:
        archive.fp=None
        raise
    archive.close()


def download(handler,screen,query):
    try:
        token=query["selection"][0]
        manifest=archive_rows(screen,screen.job(query["id"][0]),token)
    except (OSError,ValueError,KeyError,IndexError) as exc:
        return handler._send(400,dict(ok=False,error=str(exc)[:200]))
    handler.send_response(200)
    handler.send_header("Content-Type","application/zip")
    handler.send_header("Cache-Control","no-store")
    handler.send_header("Content-Disposition","attachment; filename=frames-"+token+".zip")
    handler.send_header("Connection","close")
    handler.end_headers()
    handler.close_connection=True
    try:
        stream(screen,manifest,handler.wfile)
    except (BrokenPipeError,ConnectionResetError):
        pass
    except Exception:
        import traceback
        traceback.print_exc()
