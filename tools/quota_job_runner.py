#!/usr/bin/env python3
"""Run one strict-quota TSR job through review -> audit -> XML -> staging.

Usage: quota_job_runner.py <config.json> <job> <workdir>
Writes <workdir>/status.json for the dashboard progress API.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path


BASE = Path("/opt/ue5_synth")
PY = "/opt/ad_mining/venv/bin/python"


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: quota_job_runner.py config job workdir")
    config, job, work = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    work.mkdir(parents=True, exist_ok=True)
    review, audit, xml = work / "review", work / "audit", work / "xml"
    output = Path("/data/render/tsr_v3_10") / ("walk_" + job)
    status_path = work / "status.json"
    parent = ""
    try:
        parent = json.loads(config.read_text(encoding="utf-8")).get("parent_job_id") or ""
    except Exception:
        pass

    def write(phase, **kw):
        d = {"job": job, "phase": phase, "updated": time.time(), "pid": os.getpid()}
        if parent:
            d["parent_job"] = parent
        d.update(kw)
        tmp = work / "status.json.tmp"
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(status_path)

    def step(name, args):
        with open(work / (name + ".log"), "ab") as log:
            return subprocess.run([PY] + args, stdout=log, stderr=subprocess.STDOUT).returncode

    write("running", step="quota")
    rc = step("quota", [str(BASE / "tools/tsr_quota.py"), str(config), str(review)])
    ann_dir = review / "annotations"
    has_outputs = ann_dir.is_dir() and any(ann_dir.glob("*.json"))
    if rc and not has_outputs:
        write("failed", step="quota", error="tsr_quota exit %s (0 outputs)" % rc)
        return rc
    write("auditing", step="audit")
    rc = step("audit", [str(BASE / "tools/review_tsr_quota.py"), str(review), str(audit)])
    if rc and not (audit / "audit.json").is_file() and not any(audit.glob("*.json")):
        write("failed", step="audit", error="review_tsr_quota exit %s" % rc)
        return rc
    write("xml", step="xml")
    rc = step("xml", [str(BASE / "tools/tsr_xml_review.py"), str(review), str(xml)])
    # tsr_xml_review intentionally returns 1 when any frame is
    # synthetic_only/partial_source (prelabel is still publishable).  Only
    # treat it as failure when index/summary are missing or contain errors.
    xml_ok = (xml / "index.json").is_file() and (xml / "summary.json").is_file()
    xml_err = ""
    if xml_ok:
        try:
            _xm = json.loads((xml / "summary.json").read_text(encoding="utf-8"))
            if _xm.get("errors"):
                xml_err = "xml labels have errors"
                xml_ok = False
        except Exception as exc:
            xml_err = "xml summary unreadable: %s" % exc
            xml_ok = False
    else:
        xml_err = "tsr_xml_review exit %s (no index/summary)" % rc
    if not xml_ok:
        write("failed", step="xml", error=xml_err)
        return 1
    write("staging", step="stage")
    rc = step("stage", [str(BASE / "tools/tsr_stage_task.py"), str(review),
                        str(audit), str(xml), str(output), job])
    if rc:
        write("failed", step="stage", error="tsr_stage_task exit %s" % rc)
        return rc
    summary = {}
    try:
        summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    if parent:
        for fn in ("summary.json", "task.json", "distribution_stats.json"):
            fp = output / fn
            if fp.is_file():
                try:
                    d = json.loads(fp.read_text(encoding="utf-8"))
                    d["parent_job_id"] = parent
                    fp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
                except Exception:
                    pass
    write("done", step="done", output=str(output),
          frames=summary.get("frames"), targets=summary.get("targets"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
