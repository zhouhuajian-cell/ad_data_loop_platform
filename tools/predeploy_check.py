#!/usr/bin/env python3
"""Pre-deploy gate for the 1.18.0 platform governance changes.

Runs static checks on the server checkout plus the production HTTP
regression suite. Intended to be run after syncing files and restarting
the dashboard, before declaring a deployment good.
"""
import argparse
import ast
import glob
import json
import os
import subprocess
import sys
import urllib.request


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="/opt/ue5_synth")
    ap.add_argument("--base", default="http://127.0.0.1:8010")
    args = ap.parse_args()
    root = args.root
    errors = []

    for path in [os.path.join(root, "dashboard", "server.py")] + \
                glob.glob(os.path.join(root, "tools", "*.py")):
        try:
            with open(path, encoding="utf-8") as f:
                ast.parse(f.read())
        except Exception as exc:
            errors.append("syntax %s: %s" % (os.path.basename(path), exc))

    html_path = os.path.join(root, "dashboard", "index.html")
    try:
        html = open(html_path, encoding="utf-8").read()
    except Exception as exc:
        html = ""
        errors.append("read index.html: %s" % exc)
    for marker in ("api/tasks/summary", "pinHeader", "TASK-SUBMIT-LOCK",
                   "MEDIA-PAUSE", "OBJECT-URL-GC"):
        if marker not in html:
            errors.append("missing HTML marker: " + marker)

    for path in ("/api/tasks/summary", "/api/tsr/job_list", "/v2/", "/legacy/"):
        try:
            with urllib.request.urlopen(args.base.rstrip("/") + path, timeout=20) as r:
                if r.status != 200:
                    errors.append("%s HTTP %s" % (path, r.status))
        except Exception as exc:
            errors.append("%s: %s" % (path, exc))

    sub = os.path.join(root, "tools", "test_dashboard_regression.py")
    r = subprocess.run([sys.executable, sub, "--base", args.base],
                       capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode:
        errors.append("dashboard regression failed")

    if errors:
        print("PREDEPLOY FAIL:")
        for e in errors:
            print(" -", e)
        return 1
    print("PREDEPLOY PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
