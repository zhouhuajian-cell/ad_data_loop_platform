"""Offline candidate coverage only. Never authorizes training or edits P1 data."""
from collections import Counter
from itertools import combinations


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _box(value, width, height):
    if (isinstance(value, list) and len(value) == 4
            and all(type(x) is int for x in value)):
        x, y, right, bottom = value
        if 0 <= x < right <= width and 0 <= y < bottom <= height:
            return tuple(value)
    return None


def _overlap(a, b):
    return (max(a[0], b[0]) < min(a[2], b[2])
            and max(a[1], b[1]) < min(a[3], b[3]))


def assess(record, originals=None, decisions=None):
    """Check one inner P1 record. See docs/tsr-p2-coverage.md for decision schema."""
    issues = set()
    missing = originals is None or originals == []
    if missing:
        issues.add("missing_truth")

    def rows(value, code):
        if not isinstance(value, list):
            issues.add(code)
            return []
        if any(not isinstance(row, dict) for row in value):
            issues.add(code)
        return [row if isinstance(row, dict) else {} for row in value]

    record = record if isinstance(record, dict) else {}
    frame = record.get("frame")
    frame = frame if isinstance(frame, dict) else {}
    w, h = frame.get("width"), frame.get("height")
    if not all(type(x) is int and x > 0 for x in (w, h)):
        issues.add("invalid_dimensions")
        w = h = 0
    targets = rows(frame.get("targets"), "invalid_targets")
    objects = rows(record.get("objects"), "invalid_replacements")
    if not targets or not objects:
        issues.add("incomplete_record")

    def index(items, code):
        ids = [item.get("target_id") for item in items]
        counts = Counter(key for key in ids if _text(key))
        if len(counts) != len(items):
            issues.add(code)
        return {key: item for key, item in zip(ids, items)
                if _text(key) and counts[key] == 1}

    by_id = index(targets, "invalid_target_id")
    candidates = {}
    for tid, target in by_id.items():
        box = _box(target.get("box"), w, h)
        if box is None:
            issues.add("invalid_target_box")
        else:
            candidates[tid] = box
    frequency = Counter(candidates.values())
    if any(n > 1 for n in frequency.values()):
        issues.add("duplicate_target_box")

    replaced = {}
    for tid, obj in index(objects, "invalid_replacement_id").items():
        source = _box(obj.get("source_bbox"), w, h)
        final = _box(obj.get("bbox"), w, h)
        if (not source or not final or candidates.get(tid) != source
                or by_id[tid].get("usable") is False or not _overlap(source, final)):
            issues.add("invalid_replacement")
            continue
        replaced[tid] = final

    truth = Counter()
    for obj in rows([] if missing else originals, "invalid_truth"):
        box = _box(obj.get("bbox"), w, h)
        if not box or not _text(obj.get("category")):
            issues.add("invalid_truth")
        elif box:
            truth[box] += 1
    if any(n > 1 for n in truth.values()):
        issues.add("duplicate_truth_box")

    resolved = set()
    used = set()
    for tid, box in candidates.items():
        if frequency[box] == truth[box] == 1:
            resolved.add(tid)
            used.add(box)
        elif tid in replaced:
            issues.add("missing_exact_source")

    actions = index(rows([] if decisions is None else decisions, "invalid_decision"),
                    "invalid_decision")
    claims = {}
    for tid, action in actions.items():
        box = candidates.get(tid)
        if (not box or tid in resolved or tid in replaced or frequency[box] != 1
                or not _text(action.get("review_id")) or not truth):
            issues.add("invalid_decision")
            continue
        if action.get("action") == "false_positive" and "bbox" not in action:
            resolved.add(tid)
            continue
        match = _box(action.get("bbox"), w, h)
        if (action.get("action") != "match" or truth[match] != 1
                or match in used or not _overlap(box, match)):
            issues.add("invalid_decision")
            continue
        claims.setdefault(match, []).append(tid)
    for claimants in claims.values():
        if len(claimants) == 1:
            resolved.update(claimants)
        else:
            issues.add("conflicting_matches")

    for tid, box in candidates.items():
        if tid not in resolved and tid not in replaced:
            hits = [other for other in truth if _overlap(box, other)]
            if len(hits) > 1 or any(other in used or other in claims for other in hits):
                issues.add("ambiguous_match")
            elif hits:
                issues.add("inexact_match")
    sources = {candidates[tid] for tid in replaced}
    for tid, final in replaced.items():
        if any(_overlap(final, box) for box in truth if box not in sources):
            issues.add("truth_occlusion")
        if any(_overlap(final, box) for key, box in candidates.items()
               if key not in replaced and key not in resolved):
            issues.add("candidate_occlusion")
    if any(_overlap(a, b) for a, b in combinations(replaced.values(), 2)):
        issues.add("replacement_overlap")

    unresolved = len(targets) - len(resolved)
    if unresolved:
        issues.add("unresolved_candidates")
    return dict(status="missing_truth" if missing else "review" if issues else "covered",
                remaining_targets=len(targets) - len(replaced),
                unresolved=unresolved, issues=sorted(issues))


def audit(directory):
    """Read only the pinned P1 manifest and verified JSON sidecars."""
    import hashlib
    import json
    from pathlib import Path

    root = Path(directory)
    manifest = (root / "manifest.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != (
            "82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70"):
        raise ValueError("manifest_mismatch")
    totals = Counter()
    seen = set()
    for entry in json.loads(manifest)["frames"]:
        fid = entry["frame_id"]
        raw = (root / (fid + ".json")).read_bytes()
        if fid in seen or hashlib.sha256(raw).hexdigest() != entry["json_sha256"]:
            raise ValueError("sidecar_mismatch")
        seen.add(fid)
        data = json.loads(raw)
        record = data["record"]
        if record["frame"]["frame_id"] != fid or data["truth"] is not None:
            raise ValueError("unexpected_record")
        result = assess(record)
        unusable = sum(t["usable"] is False for t in record["frame"]["targets"])
        totals.update(result["issues"])
        totals.update(dict(frames=1, replacements=len(record["objects"]),
                           remaining_targets=result["remaining_targets"],
                           remaining_frames=int(result["remaining_targets"] > 0),
                           unresolved=result["unresolved"], unusable_targets=unusable,
                           unusable_frames=int(unusable > 0)))
    return dict(totals)


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=audit.__doc__)
    parser.add_argument("directory")
    print(json.dumps(audit(parser.parse_args().directory), sort_keys=True))
