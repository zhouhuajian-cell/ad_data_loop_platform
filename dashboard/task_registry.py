"""One normalised task registry for the Task Center.

The legacy task sources stay untouched (they own execution); this adapter maps
them to one row shape: job, module (CLIP/CLEAN/TSR/OBJ/GND), state, progress,
source, error, plus module-specific metadata.
"""
import time


def _row(job, module, state, **kw):
    row = dict(job=job, module=module, state=state or "unknown", created=0, frames=0,
               done=0, n=0, source="", country="", error="")
    row.update({k: v for k, v in kw.items() if v is not None})
    return row


def build_registry(manual, clip, quota, cleaning, clip_progress, task_meta):
    by = {}

    def upsert(row):
        job = str(row.get("job") or "")
        if not job:
            return
        prev = by.get(job, {})
        merged = dict(prev)
        merged.update(row)
        by[job] = merged

    # CLIP evidence/context jobs, one row per project task.
    for j in clip_progress or []:
        running = int(j.get("detect_running") or 0) + int(j.get("context_running") or 0)
        waiting = int(j.get("detect_queued") or 0) + int(j.get("context_waiting") or 0)
        failed = int(j.get("detect_failed") or 0) + int(j.get("context_failed") or 0)
        stage = ("Context 推理中" if int(j.get("context_running") or 0) > 0
                 else "Detect 推理中" if int(j.get("detect_running") or 0) > 0
                 else "等待 Context" if int(j.get("context_waiting") or 0) > 0
                 else "等待 Detect" if int(j.get("detect_queued") or 0) > 0
                 else "有失败任务" if failed > 0 else "已完成")
        state = ("paused" if j.get("paused") else "running" if running > 0 else
                 "queued" if waiting > 0 else "failed" if failed > 0 else "done")
        upsert(_row("clip:" + str(j.get("project")), "CLIP", state,
                    displayName=str(j.get("project")) + " · Clip 自动判定",
                    frames=int(j.get("total") or 0), n=int(j.get("total") or 0),
                    done=int(j.get("context_done") or 0), source="Clip 自动判定 · " + stage,
                    params={"project": j.get("project"), "progress": j}))

    # Production Clip task API rows (OBJ/GND/TSR).
    for mod in ("obj", "gnd", "tsr"):
        for t in (clip or {}).get(mod, []) or []:
            upsert(_row(t.get("job"), str(t.get("module") or mod).upper(), t.get("state"),
                        created=Number(t.get("created")), elapsed=t.get("elapsed"),
                        frames=Number(t.get("frames")), done=Number(t.get("done")),
                        n=Number(t.get("output_count") or t.get("done")),
                        source=t.get("source") or "", country=t.get("country") or "",
                        error=t.get("error") or "", versions=t.get("versions"),
                        dataset=t.get("dataset") or "", pin_class=t.get("pin_class") or "",
                        trajectory=t.get("trajectory") or "",
                        asset_classes=t.get("asset_classes") or [], mat=t.get("mat") or "",
                        lanes=t.get("lanes"), marking_mode=t.get("mode") or "",
                        auto_qc_rate=t.get("auto_qc_rate"), quota_gap=t.get("quota_gap"),
                        training_eligible=t.get("training_eligible"),
                        parent_job=t.get("parent_job") or ""))
        for r in (manual or {}).get(mod, []) or []:
            p = r.get("params") or {}
            t0, t1 = r.get("t0"), r.get("t1")
            upsert(_row(r.get("id"), str(r.get("kind") or mod).upper(), r.get("state"),
                        created=Number(t0), elapsed=(max(0, Number(t1)-Number(t0)) if t1 and t0 else None),
                        frames=Number(r.get("total")), done=Number(r.get("n")), n=Number(r.get("n")),
                        source=r.get("source") or "", country=r.get("country") or "",
                        error=r.get("err") or "", versions=r.get("versions"),
                        trajectory=p.get("trajectory_mode") or "",
                        asset_classes=([p.get("cls")] if p.get("cls") else []),
                        mat=p.get("mat") or "", lanes=p.get("lanes"),
                        marking_mode=p.get("marking_mode") or ""))

    for q in quota or []:
        upsert(_row(q.get("job"), "TSR", q.get("state"), created=Number(q.get("created")),
                    frames=Number(q.get("frames")),
                    done=(Number(q.get("frames")) if q.get("state") == "done" else 0),
                    n=Number(q.get("output_count")), source=q.get("source") or "",
                    country=q.get("country") or "FI", error=q.get("error") or "",
                    dataset=q.get("dataset") or "", auto_qc_rate=q.get("auto_qc_rate"),
                    quota_gap=q.get("quota_gap"), parent_job=q.get("parent_job") or "",
                    phase=q.get("phase"), step=q.get("step")))

    for c in cleaning or []:
        upsert(_row(c.get("job"), "CLEAN", c.get("state") or "done",
                    created=Number(c.get("created")), frames=Number(c.get("frames")),
                    done=Number(c.get("done")), n=Number(c.get("output_count")),
                    scanned=Number(c.get("scanned")), source=c.get("source") or "",
                    country=c.get("country") or "", error=c.get("error") or "",
                    dataset=c.get("dataset") or "", customName=c.get("name") or ""))

    meta = task_meta or {}
    for job, row in by.items():
        m = meta.get(job) or {}
        if m.get("name"):
            row["customName"] = m["name"]
        row["archived"] = bool(m.get("archived"))
        if m.get("paused") and row.get("state") in ("running", "queued"):
            row["state"] = "paused"
        if not row.get("displayName"):
            row["displayName"] = row.get("customName") or (str(row.get("module")) + " · " + job)
    return sorted(by.values(), key=lambda r: (r.get("created") or 0), reverse=True)


def Number(v):
    try:
        return int(float(v or 0))
    except (TypeError, ValueError):
        return 0
