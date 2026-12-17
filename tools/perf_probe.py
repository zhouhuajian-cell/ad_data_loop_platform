#!/usr/bin/env python3
"""Lightweight dashboard latency probe (stdlib only).

Used for the 1.18.0 performance baseline. It measures server response
latency and payload size for the task-center and dataset endpoints.
"""
import argparse
import json
import statistics
import time
import urllib.request


ENDPOINTS = [
    ("/", "dashboard HTML"),
    ("/api/tasks/summary", "task-center aggregate"),
    ("/api/tsr/job_list", "TSR job list"),
    ("/api/taskclip/list?module=tsr", "taskclip TSR list"),
    ("/api/taskclip/list?module=obj", "taskclip OBJ list"),
    ("/api/render/jobs?module=tsr", "manual TSR list"),
    ("/tsr_dataset?job=FI_20261216_ACTUAL_950", "TSR dataset page"),
]


def probe(base, path, runs, timeout):
    url = base.rstrip("/") + path
    times = []
    size = 0
    status = None
    for i in range(runs + 1):
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                body = resp.read()
                status = resp.status
        except Exception as exc:
            return {"path": path, "error": str(exc)[:200]}
        elapsed = (time.perf_counter() - t0) * 1000.0
        if i == 0:
            size = len(body)
        else:
            times.append(elapsed)
    ordered = sorted(times)
    p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
    return {
        "path": path,
        "status": status,
        "bytes": size,
        "median_ms": round(statistics.median(times), 1),
        "p95_ms": round(p95, 1),
        "min_ms": round(min(times), 1),
        "max_ms": round(max(times), 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8010")
    ap.add_argument("--runs", type=int, default=7)
    ap.add_argument("--timeout", type=float, default=60.0)
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    results = []
    print("| 接口 | 说明 | HTTP | 响应大小 | 中位数 ms | P95 ms |")
    print("|---|---|---:|---:|---:|---:|")
    for path, label in ENDPOINTS:
        r = probe(args.base, path, args.runs, args.timeout)
        r["label"] = label
        results.append(r)
        if "error" in r:
            print("| `%s` | %s | ERR | - | - | - |" % (path, label))
        else:
            print("| `%s` | %s | %s | %d B | %s | %s |" % (
                path, label, r["status"], r["bytes"],
                r["median_ms"], r["p95_ms"]))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        print("\nJSON:", args.json)


if __name__ == "__main__":
    main()
