"""Per-output cancellation. A single atomic decision arbitrates stop vs publication."""
import json
import os
import tempfile
import time


def decision(out):
    try:
        with open(os.path.join(out, ".tsr-decision"), encoding="ascii") as f:
            return f.read()
    except FileNotFoundError:
        return None


def claim(out, value):
    with tempfile.NamedTemporaryFile(dir=out, delete=False) as f:
        tmp = f.name
        f.write(value.encode("ascii"))
    try:
        os.link(tmp, os.path.join(out, ".tsr-decision"))
        return True
    except FileExistsError:
        return False
    finally:
        os.unlink(tmp)


def checkpoint(out, publish=False):
    if publish and claim(out, "publish"):
        return
    if decision(out) == "stop":
        # SystemExit survives broad Exception handlers in scan callbacks.
        raise SystemExit(0)


def mark_stopped(progress):
    try:
        with open(progress, encoding="utf8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data.update(phase="stopped", alive=False, error="用户已停止")
    with open(progress, "w", encoding="utf8") as f:
        json.dump(data, f)


def wait_for_slot(lock, out, acquire):
    while True:
        checkpoint(out)
        try:
            acquire(lock)
        except BlockingIOError:
            time.sleep(0.5)
        else:
            checkpoint(out)
            return
