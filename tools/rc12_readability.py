"""Readability proxies for max_speed only. Never used as Hard_recog labels."""
import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

if __package__:
    from .rc12_sign_data import LEDGER, OUTPUT, RAW, checked, reading, select, sign_bounds
else:
    from rc12_sign_data import LEDGER, OUTPUT, RAW, checked, reading, select, sign_bounds


def classify(a, number):
    if not (a.get("firstAttribute") == "LIMIT" and a.get("LimitType") == "SPEED"
            and a.get("type") == "MAXSPEED" and a.get("LimitTypeOverseas") == "no"):
        return "unknown", "ambiguous_type"
    if number is not None and number == reading(a, "max_speed"):
        return "clear", "obvious_uncovered_number"
    if number is not None:
        return "unknown", "inconsistent_number"
    value = a.get("fValue", "").strip()
    if a.get("definition") == "fuzzy":
        if not value or re.fullmatch(r"0(?:\.0+)?", value):
            return "unreadable_proxy", "fuzzy_without_number"
        return "unknown", "fuzzy_with_value"
    return "unknown", "insufficient_evidence"


def review(rows, xml):
    targets = {}
    for o in ET.fromstring(xml).findall(".//TrafficSign/Object"):
        a = o.attrib
        if a.get("labelType") == "POS" and a.get("isVirtualScene") == "false":
            try:
                key = sign_bounds(a)
            except (KeyError, ValueError):
                continue
            targets.setdefault(key, []).append(a)
    for row in rows:
        found = targets.get(tuple(row["box"]), [])
        if not found:
            raise ValueError("Source box missing")
        a = found[0] if len(found) == 1 else {}
        status, reason = (classify(a, row["number"]) if a else ("unknown", "ambiguous_box"))
        yield dict(sha=row["sha"], box=row["box"], code=row["code"], readability=status,
                   reason=reason, number=row["number"] if status == "clear" else None,
                   definition=a.get("definition"), isCovered=a.get("isCovered"), verified_truth=False)


def run(split, summary, records):
    data = Path(split + ".jsonl").read_bytes()
    if hashlib.sha256(data).hexdigest() != summary["sha256"]:
        raise ValueError("Frozen index changed")
    by_hash = {}
    seen = set()
    for row in map(json.loads, data.splitlines()):
        if row["code"] != "max_speed":
            continue
        key = (row["sha"], tuple(row["box"]))
        if key in seen:
            raise ValueError("Nonunique source key")
        seen.add(key)
        by_hash.setdefault(row["sha"], []).append(row)
    if len(seen) != summary["codes"]["max_speed"]:
        raise ValueError("Unexpected number of max_speed rows")
    counts = Counter()
    path = Path(split + "_readability.jsonl")
    if path.exists():
        raise ValueError("Existing sidecar")
    partial = path.with_suffix(".partial")
    with partial.open("x") as out:
        for sha, rows in by_hash.items():
            r = records[sha]
            src = RAW / r["path"]
            if r["status"] != split or any(row["path"] != str(src) for row in rows):
                raise ValueError("Source split or path mismatch")
            xml = checked(src.with_suffix(".xml"), r["xml_sha"])
            for item in review(rows, xml):
                counts[item["reason"]] += 1
                out.write(json.dumps(item, separators=(",", ":")) + "\n")
    partial.rename(path)
    print(split, counts, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)


if __name__ == "__main__":
    if (Path.cwd() != OUTPUT or OUTPUT.resolve() != OUTPUT
            or not all(os.statvfs(p).f_flag & os.ST_RDONLY for p in (RAW, LEDGER))):
        raise ValueError("Unexpected workspace")
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:2])
    report = json.loads(Path("summary.json").read_bytes())
    ledger = LEDGER.read_bytes()
    if hashlib.sha256(ledger).hexdigest() != report["ledger_sha256"]:
        raise ValueError("Frozen ledger changed")
    index = {r["sha"]: r for r in select(ledger.splitlines())}
    for name in ("val", "train"):
        run(name, report["splits"][name], index)
