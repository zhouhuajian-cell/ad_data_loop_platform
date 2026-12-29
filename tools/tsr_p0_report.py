"""Build the TSR P0 dashboard snapshot from terminal frame records."""

import json
import os
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def _number(value, name):
    if type(value) is not int or value < 0:
        raise ValueError("invalid nonnegative integer: " + name)
    return value


def _batch(identifier, total):
    return dict(id=identifier, total=total, done=0, passed=0, failed=0)


def summarize(info, results, stats, delivery=None, samples=None):
    """Count one terminal outcome per frame, independent of retry volume."""
    counts = {key: _number(info[key], key) for key in (
        "scanned", "excluded", "valid", "detected", "boxes", "candidates")}
    total = counts["candidates"]
    size = _number(info["batch_size"], "batch_size")
    if not size:
        raise ValueError("batch_size must be positive")
    batches = [_batch(start // size + 1, min(size, total - start))
               for start in range(0, total, size)]
    unknown = _batch("未归批", None)
    reasons = Counter()
    seen = {}
    counts.update(queued=_number(stats["pending"], "pending"),
                  running=_number(stats["running"], "running"),
                  attempts=0, rendered=0, qc_passed=0, recovered=0,
                  failed=0, exceptions=0)
    for result in results:
        frame = result["frame_id"]
        if frame in seen:
            if seen[frame] != result:
                raise ValueError("conflicting terminal results for one frame")
            continue
        seen[frame] = result
        status = result["status"]
        if status not in ("passed", "failed"):
            raise ValueError("invalid terminal status")
        identifier = result.get("batch_id")
        if identifier is None and status == "failed":
            batch = unknown
        else:
            if isinstance(identifier, str) and identifier.isdecimal():
                identifier = int(identifier)
            if type(identifier) is not int or not 1 <= identifier <= len(batches):
                raise ValueError("invalid batch_id")
            batch = batches[identifier - 1]
            if batch["done"] >= batch["total"]:
                raise ValueError("terminal results exceed batch capacity")
        batch["done"] += 1
        batch[status] += 1
        attempts = result.get("attempts") or []
        counts["attempts"] += len(attempts)
        counts["rendered"] += any(a.get("rendered") is True for a in attempts)
        last = attempts[-1] if attempts else {}
        counts["exceptions"] += last.get("route", result.get("route")) == "exception"
        if status == "passed":
            counts["qc_passed"] += 1
            if len(attempts) > 1 and attempts[0].get("passed") is False:
                counts["recovered"] += 1
        else:
            counts["failed"] += 1
            reasons[result.get("reason") or last.get("reason") or "unknown"] += 1
    if unknown["done"]:
        batches.append(unknown)
    counts["done"] = counts["qc_passed"] + counts["failed"]
    if counts["done"] > total:
        raise ValueError("terminal results exceed candidates")

    package = dict(delivery or {})
    package["readback"] = package.get("readback") is True
    package["training_eligible"] = package.get("training_eligible") is True
    package.setdefault("mode", "")
    package.setdefault("package_name", "")
    package.setdefault("blockers", [])
    counts["delivered"] = (_number(package.get("count", 0), "delivery.count")
                           if package["readback"] else 0)
    report = {k: info[k] for k in ("job_id", "country", "source_job", "state")}
    if info.get("target") is not None:
        report["target"] = _number(info["target"], "target")
    report.update(updated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  controls=info.get("controls") is True, counts=counts,
                  reasons=dict(reasons), batches=batches, delivery=package,
                  samples=list(samples or []))
    return report


def write_html(report, template_path, output_path):
    """Insert data before the dashboard script and atomically publish UTF-8."""
    template = Path(template_path).read_text(encoding="utf-8")
    marker = "<script>"
    if marker not in template:
        raise ValueError("dashboard script missing")
    # Parse as JSON even for keys such as __proto__. Escape HTML delimiters
    # after quoting the JSON string so the HTML tokenizer never sees them.
    payload = json.dumps(report, ensure_ascii=False, allow_nan=False,
                         separators=(",", ":"))
    quoted = json.dumps(payload, ensure_ascii=True).replace("<", r"\u003c")
    injection = "<script>window.TSR_REPORT=JSON.parse(" + quoted + ");</script>\n"
    html = template.replace(marker, injection + marker, 1)
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(dir=str(output.parent), delete=False)
    try:
        with temp:
            temp.write(html.encode("utf-8"))
        os.replace(temp.name, output)
    finally:
        Path(temp.name).unlink(missing_ok=True)
