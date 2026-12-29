"""Offline comparison of independently reviewed sign meanings within one locale."""

SPEEDS = {"speed_limit", "advisory_speed"}
PICTOGRAMS = {"crosswalk", "no_overtaking", "no_entry", "stop", "give_way"}


def _score(value):
    return type(value) in (int, float) and 0 <= value <= 1


def _interpret(record, role, threshold, excluded_id=None):
    result = dict(role=role, kind="unknown", value=None, unit=None, confidence=None,
                  visible_text=None, evidence_id=None, reason="missing_evidence")
    if not isinstance(record, dict) or record.get("role") != role:
        return result
    ref = record.get("evidence_id")
    if not isinstance(ref, str) or not ref.strip() or ref.strip() == excluded_id:
        return result
    result["evidence_id"] = ref.strip()
    text = record.get("visible_text")
    if isinstance(text, str):
        result["visible_text"] = text.strip() or None
    score = record.get("confidence")
    if not _score(score):
        return dict(result, reason="invalid_confidence")
    result["confidence"] = score
    if record.get("reviewed") is not True:
        return dict(result, reason="unreviewed")
    if score < threshold:
        return dict(result, reason="low_confidence")
    kind, value, unit = record.get("kind"), record.get("value"), record.get("unit")
    if not isinstance(kind, str) or kind not in SPEEDS | PICTOGRAMS:
        return dict(result, reason="unresolved_kind")
    if kind in SPEEDS:
        if type(value) is not int or not 1 <= value <= 999 or unit not in ("km/h", "mph"):
            return dict(result, reason="invalid_reading")
        if text is not None and result["visible_text"] != str(value):
            return dict(result, reason="reading_conflict")
    elif value is not None or unit is not None or text is not None:
        return dict(result, reason="unexpected_reading")
    return dict(result, kind=kind, value=value, unit=unit, reason=None)


def compare_signs(original, asset, *, minimum_confidence):
    """Return JSON-ready fields. Equality grants no permission to replace a sign."""
    if not _score(minimum_confidence):
        raise ValueError("minimum_confidence must be a number in [0, 1]")
    source = _interpret(original, "original", minimum_confidence)
    target = _interpret(asset, "asset", minimum_confidence, source["evidence_id"])
    comparison = "review"
    if "unknown" not in (source["kind"], target["kind"]):
        equal = all(source[key] == target[key] for key in ("kind", "value", "unit"))
        comparison = "same" if equal else "different"
    return dict(original=source, asset=target, comparison=comparison)
