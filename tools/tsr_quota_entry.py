"""Server entry point for the TSR quota workflow."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parents[1]
PYTHON = "/opt/ad_mining/venv/bin/python"
WORK = Path("/data/avsynth/experiments/tsr_crossshape_test")


def main():
    if len(sys.argv) != 2 or os.getenv("QUOTA_LIMIT", "0") not in ("", "0"):
        raise SystemExit("Use tsr_quota.py --quota for smaller review runs")
    run = Path(tempfile.mkdtemp(prefix="tsr_", dir=WORK))
    print("TSR review:", run, flush=True)
    result = subprocess.run(
        [
            PYTHON,
            BASE / "tools/tsr_quota.py",
            Path(sys.argv[1]),
            run / "review",
        ]
    )
    if not (run / "review/progress.json").exists():
        return result.returncode or 1
    audit = subprocess.run(
        [PYTHON, BASE / "tools/review_tsr_quota.py", run / "review", run / "audit"]
    )
    labels = subprocess.run(
        [PYTHON, BASE / "tools/tsr_xml_review.py", run / "review", run / "xml"]
    )
    print("Review only. No publication.", flush=True)
    return result.returncode or audit.returncode or labels.returncode


if __name__ == "__main__":
    raise SystemExit(main())
