#!/usr/bin/env python3
"""1.18.0 dashboard regression checks (stdlib only, safe against production).

Checks:
  * core pages and task-center APIs return 200
  * task-center aggregate API keeps its manual/clip contract
  * TSR task list still exposes the current actual-950 task
  * deployed HTML contains the 1.18.0 guards/markers
  * response latency against a broad server-side budget
  * a malformed /api/tsr/render POST does not create a task

No task is created by this script.
"""
import argparse
import json
import statistics
import sys
import time
import urllib.error
import urllib.request


def fetch(url, method="GET", data=None, timeout=30):
    req = urllib.request.Request(url, method=method, data=data)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            return resp.status, body, (time.perf_counter() - t0) * 1000.0
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), (time.perf_counter() - t0) * 1000.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8010")
    args = ap.parse_args()
    base = args.base.rstrip("/")
    failures = []
    checks = 0

    def check(cond, name):
        nonlocal checks
        checks += 1
        if cond:
            print("PASS", name)
        else:
            print("FAIL", name)
            failures.append(name)

    # page + markers
    code, body, ms = fetch(base + "/")
    html = body.decode("utf-8", "replace")
    check(code == 200, "GET / = 200")
    check("api/tasks/summary" in html, "HTML uses tasks summary API")
    check("pinHeader" in html, "HTML has module-aware task columns")
    check("TASK-SUBMIT-LOCK" in html, "HTML has task submit lock")
    check("LEGACY-TASKS-JS-DISABLED" in html, "legacy TASKS-JS disabled")
    check(ms < 500, "GET / latency < 500ms")

    # task-center aggregate
    lat = []
    payload = None
    codes = []
    for _ in range(3):
        code, body, ms = fetch(base + "/api/tasks/summary")
        lat.append(ms)
        codes.append(code)
        if code == 200:
            payload = json.loads(body.decode("utf-8"))
    check(all(c == 200 for c in codes) and payload is not None, "GET /api/tasks/summary = 200 JSON")
    check(isinstance(payload, dict) and payload.get("ok") is True, "summary ok=True")
    manual = (payload or {}).get("manual") or {}
    clip = (payload or {}).get("clip") or {}
    check(all(k in manual for k in ("obj", "gnd", "tsr")), "summary manual keys")
    check(all(k in clip and isinstance(clip[k], list) for k in ("obj", "gnd", "tsr")), "summary clip lists")
    check(statistics.median(lat) < 2000, "summary median latency < 2000ms")

    # TSR job list
    code, body, ms = fetch(base + "/api/tsr/job_list")
    jobs = json.loads(body.decode("utf-8")).get("jobs", []) if code == 200 else []
    names = {j.get("job") for j in jobs}
    check(code == 200 and "FI_20261216_ACTUAL_950" in names, "TSR job list exposes FI_20261216_ACTUAL_950")
    check(ms < 2000, "TSR job list latency < 2000ms")

    # manual task list route remains
    code, body, ms = fetch(base + "/api/render/jobs?module=tsr")
    d = json.loads(body.decode("utf-8")) if code == 200 else {}
    check(code == 200 and d.get("ok") is True and isinstance(d.get("tasks"), list),
          "manual TSR list contract intact")

    # quality/quota metadata on TSR job detail
    code, body, _ = fetch(base + "/api/tsr/job_detail?job=FI_20261216_ACTUAL_950")
    d = json.loads(body.decode("utf-8")) if code == 200 else {}
    check(code == 200 and d.get("auto_qc_rate") is not None, "job_detail exposes auto_qc_rate")
    check("quota_gap" in d and "targets_actual" in d, "job_detail exposes quota metadata")
    st = d.get("statuses") or {}
    check(all(k in st for k in ("run", "quota", "quality", "annotation", "delivery")),
          "job_detail exposes five task states")
    check(st.get("quota") == "satisfied" and st.get("quality") == "pending_review",
          "actual-950 quota satisfied / quality pending_review")

    # distribution page
    code, _, _ = fetch(base + "/tsr_dataset?job=FI_20261216_ACTUAL_950")
    check(code == 200, "TSR dataset page = 200")

    # V2 pilot shell (Vue/Vite build)
    code, body, _ = fetch(base + "/v2/")
    v2html = body.decode("utf-8", "replace")
    check(code == 200 and "/v2/assets/" in v2html, "V2 pilot index served with built assets")
    code, body, _ = fetch(base + "/v2/tasks")
    check(code == 200 and b"/v2/assets/" in body, "V2 SPA history fallback = 200")
    code, body, _ = fetch(base + "/v2/results/FI_20261216_ACTUAL_950")
    check(code == 200 and b"/v2/assets/" in body, "V2 result viewer fallback = 200")
    code, body, _ = fetch(base + "/v2/workbench")
    check(code == 200 and b"/v2/assets/" in body, "V2 workbench fallback = 200")
    code, body, _ = fetch(base + "/v2/quality/FI_20261216_ACTUAL_950")
    check(code == 200 and b"/v2/assets/" in body, "V2 quality report fallback = 200")
    code, body, _ = fetch(base + "/v2/library")
    check(code == 200 and b"/v2/assets/" in body, "V2 asset library fallback = 200")
    code, body, _ = fetch(base + "/v2/delivery")
    check(code == 200 and b"/v2/assets/" in body, "V2 delivery page fallback = 200")
    code, body, _ = fetch(base + "/api/delivery/datasets")
    dd = json.loads(body.decode("utf-8")) if code == 200 else {}
    check(code == 200 and dd.get("ok") is True and isinstance(dd.get("datasets"), list),
          "delivery dataset overview API ok")
    code, body, _ = fetch(base + "/api/delivery/precheck?job=FI_20261216_ACTUAL_950")
    pc = json.loads(body.decode("utf-8")) if code == 200 else {}
    check(code == 200 and pc.get("ok") is True and isinstance(pc.get("checks"), list),
          "delivery precheck API ok")
    code, body, _ = fetch(base + "/api/delivery/export_package", method="POST",
                          data=b'{"job":"FI_20261216_ACTUAL_950","mode":"bad"}')
    ed = json.loads(body.decode("utf-8")) if body else {}
    check(code == 400 and ed.get("ok") is False, "invalid export mode -> 400")
    code, body, _ = fetch(base + "/api/delivery/export_records")
    er = json.loads(body.decode("utf-8")) if code == 200 else {}
    check(code == 200 and er.get("ok") is True and isinstance(er.get("records"), list),
          "delivery export records API ok")
    code, body, _ = fetch(base + "/api/tsr/library_meta?country=FI")
    md = json.loads(body.decode("utf-8")) if code == 200 else {}
    check(code == 200 and md.get("ok") is True and len(md.get("classes") or []) > 0,
          "TSR asset metadata API ok")
    quote = __import__("urllib.parse", fromlist=["quote"]).quote
    sample_path = "/mnt/to_label_new/05_tlts/待送标/result/芬兰(FI)-已仿真/day_2212"
    code, body, _ = fetch(base + "/api/tsr/path_info?path=" + quote(sample_path))
    info = json.loads(body.decode("utf-8")) if code == 200 else {}
    check(code == 200 and info.get("ok") is True and info.get("country") == "FI",
          "TSR path check returns country/count")
    code, body, _ = fetch(base + "/api/tsr/quota_templates")
    qd = json.loads(body.decode("utf-8")) if code == 200 else {}
    tids = [t.get("id") for t in (qd.get("templates") or [])]
    check(code == 200 and qd.get("ok") is True and "FI_STRICT_950" in tids,
          "TSR quota templates exposed")
    code, body, _ = fetch(base + "/legacy/")
    check(code == 200 and b"PerceptionSim" in body, "legacy fallback redirect resolves to old page")

    # malformed render POST must fail without creating a task
    code, body, _ = fetch(base + "/api/tsr/render", method="POST",
                          data=b'{"foo":1}')
    d = json.loads(body.decode("utf-8")) if body else {}
    check(code == 400 and d.get("ok") is False, "malformed render POST -> 400")

    # invalid quota submit must be rejected without creating a quota job
    code, body, _ = fetch(base + "/api/tsr/quota_start", method="POST",
                          data=b'{"template_id":"FI_STRICT_950","quotas":{"speed_limit_60_v2":-1}}')
    d = json.loads(body.decode("utf-8")) if body else {}
    check(code == 400 and d.get("ok") is False, "invalid quota_start -> 400")

    # manual review input validation (does not write a record)
    code, body, _ = fetch(base + "/api/task_review", method="POST",
                          data=b'{"job":"bad","stem":"x","status":"approved"}')
    d = json.loads(body.decode("utf-8")) if body else {}
    check(code == 400 and d.get("ok") is False, "invalid task_review -> 400")
    code, body, _ = fetch(base + "/api/task_review?job=FI_20261216_ACTUAL_950")
    d = json.loads(body.decode("utf-8")) if body else {}
    check(code == 200 and d.get("ok") is True and "counts" in d, "task_review read API ok")
    code, body, _ = fetch(base + "/api/assets/lifecycle?module=tsr&country=FI&class=x")
    d = json.loads(body.decode("utf-8")) if body else {}
    check(code == 200 and d.get("ok") is True and "record" in d, "asset lifecycle read API ok")
    code, body, _ = fetch(base + "/api/assets/lifecycle", method="POST",
                          data=b'{"module":"bad","lifecycle":"verified"}')
    d = json.loads(body.decode("utf-8")) if body else {}
    check(code == 400 and d.get("ok") is False, "invalid asset lifecycle -> 400")

    print("SUMMARY %d checks, %d failed" % (checks, len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
