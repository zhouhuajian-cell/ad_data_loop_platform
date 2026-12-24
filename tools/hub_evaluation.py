"""Run a frozen evaluator under its caller's GPU lock. Exit 75 means retry later."""
from pathlib import Path
import subprocess
import tempfile
import sys


def evaluate(command, output, health):
    target=Path(output)
    if target.exists():
        raise FileExistsError(target)
    if health["vote_retry_after_s"] or health["vote_resident"]:
        print("scene_vote busy, retry later",health["vote_retry_after_s"])
        raise SystemExit(75)
    with tempfile.TemporaryDirectory(dir=target.parent,prefix=".hub-eval-") as temp:
        work=Path(temp)/target.name
        args=list(command)
        args[args.index(str(target))]=str(work)
        result=subprocess.run(args,stderr=subprocess.PIPE,text=True)
        if result.returncode:
            if result.stderr.strip().split("\n")[-1].startswith(
                    "RuntimeError: GPU service: scene_vote busy; retry_after_s="):
                print("scene_vote busy, retry later")
                raise SystemExit(75)
            sys.stderr.write(result.stderr)
            result.check_returncode()
        if not all((work/name).is_file() for name in ("report.json","predictions.json")):
            raise RuntimeError("incomplete evaluation")
        if target.exists():
            raise FileExistsError(target)
        work.rename(target)
