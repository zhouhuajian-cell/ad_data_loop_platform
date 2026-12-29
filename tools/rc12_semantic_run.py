"""Offline RO review replay. Uses only local files, never loads a detector."""
import hashlib
import io
import json
import re
from collections import Counter
from pathlib import Path

from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cv2


@lru_cache(maxsize=1)
def patterns():
    bank = []
    for path in ("arialbd.ttf", "ARIALN.TTF"):
        font = ImageFont.truetype(str(local(Path("C:/Windows/Fonts") / path)), 64)
        for n in range(10, 151, 10):
            img = Image.new("L", (200, 100))
            ImageDraw.Draw(img).text((0, 0), str(n), font=font, fill=255)
            glyph = np.asarray(img.crop(img.getbbox()))
            for w in ((31, 37, 43) if n < 100 else (43, 48, 54)):
                for h in (29, 34, 39):
                    template = cv2.resize(glyph, (w, h), interpolation=cv2.INTER_AREA)
                    left = (60 - w) // 2
                    padded = np.pad(template, ((5, 5), (left, 60 - w - left)))
                    bank.append((n, cv2.GaussianBlur(padded, (5, 5), 1.25)))
    return bank


def crossing_score(rgb):
    # Geometric reference independent of both collections of photographs.
    reference = np.full((80, 80), 65, np.uint8)
    cv2.fillConvexPoly(reference, np.array([[40, 4], [4, 74], [76, 74]], np.int32), 240)
    cv2.circle(reference, (40, 24), 3, 15, -1)
    for x in (28, 52):
        cv2.line(reference, (40, 31), (x, 44), 15, 3)
        cv2.line(reference, (40, 46), (x, 63), 15, 4)
    cv2.line(reference, (40, 31), (40, 46), 15, 5)
    for x in range(16, 68, 12):
        cv2.line(reference, (x, 59), (x, 71), 15, 4)
    gray = cv2.GaussianBlur(rgb.mean(axis=2).astype(np.uint8), (5, 5), 1)
    padded = np.pad(gray, 12, mode="edge")
    return max(float(cv2.matchTemplate(padded, cv2.resize(reference, (s, s)),
                                       cv2.TM_CCOEFF_NORMED).max()) for s in (65, 75, 85, 95))


def inspect_crop(image):
    rgb = np.asarray(image.resize((80, 80))).astype(np.float32)
    red, green, blue = rgb.transpose(2, 0, 1)
    delta = float(np.mean((red - blue) / (red + blue + 20)))
    if delta < -.04:
        score = crossing_score(rgb)
        return dict(kind="crosswalk" if score >= .45 else "unknown", value=None,
                    chroma=round(delta, 4), correlation=round(score, 4))
    ink = 255 - (red * .65 + green * .35).astype(np.uint8)
    scores = {}
    for angle in (-12, -6, 0, 6, 12):
        rotation = cv2.getRotationMatrix2D((40, 40), angle, 1)
        aligned = cv2.warpAffine(ink, rotation, (80, 80))[10:70, 4:76]
        for n, template in patterns():
            score = float(cv2.matchTemplate(aligned, template, cv2.TM_CCOEFF_NORMED).max())
            scores[n] = max(scores.get(n, -1), score)
    first, second = sorted(scores, key=scores.get, reverse=True)[:2]
    hit = scores[first] >= .5
    return dict(kind="speed_limit" if hit else "unknown", value=first if hit else None,
                chroma=round(delta, 4), correlation=round(scores[first], 4),
                runner_up=second, margin=round(scores[first] - scores[second], 4))


def local(path):
    if path.drive.upper() != "C:" or ".." in path.parts or not path.is_absolute():
        raise ValueError("Local C drive required")
    for item in (path, *path.parents):
        if item.is_symlink() or item.is_junction():
            raise ValueError("Linked paths prohibited")
    return path


def checked_bytes(path, digest):
    data = local(path).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Digest mismatch: {path.name}")
    return data


def read_review(token, automatic):
    """Keep the AI review and automated cross-check separate from ground truth."""
    blue = isinstance(token, str) and bool(re.fullmatch("blue[1-9][0-9]{0,2}", token))
    if token == "c":
        kind, value, text = "crosswalk", None, None
    elif isinstance(token, str) and re.fullmatch("[1-9][0-9]{0,2}", token):
        kind, value, text = "speed_limit", int(token), token
    else:
        kind, value, text = "unknown", None, token[4:] if blue else None
    agrees = kind == automatic["kind"] and value == automatic["value"]
    confidence = 0 if kind == "unknown" else (.9 if agrees else .75)
    return dict(kind=kind, value=value, unit="unknown" if text else None,
                visible_text=text, confidence=confidence, automatic=automatic,
                automatic_agrees=agrees, blue_number=blue)


def decision(left, right):
    if left["kind"] == "crosswalk" and right["blue_number"]:
        return "conflict", "lost_crossing"
    if "unknown" in (left["kind"], right["kind"]):
        return "uncertain", "unresolved_kind"
    if left["kind"] != right["kind"]:
        return "conflict", "function_changed"
    if left["value"] != right["value"]:
        return "changed_value", "speed_digits_changed_unit_unknown"
    return "consistent", "same_visible_function_and_digits"


def inspect_image(data, row):
    with Image.open(io.BytesIO(data)) as image:
        box = row["synthetic"]["source_bbox"]
        x, y, u, v = box
        if image.size != (row["width"], row["height"]) or not (
                0 <= x < u <= image.width and 0 <= y < v <= image.height):
            raise ValueError("Invalid image size or crop")
        return inspect_crop(image.crop(box).convert("RGB"))


def run(root):
    delivery = root / "platform" / "数据交付"
    private = root / "rc11-private"
    output = local(private / "rc12")
    prefix = "RO-890de4a3-"
    originals = delivery / (prefix + "P2-原标回流")
    p1 = delivery / (prefix + "P1") / "82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70"
    reviewed = delivery / (prefix + "语义复核") / "0866cb0d860d716a1f91b35f4b423ec2a2cf431ee7bfdda1d5a96745f6489604"
    evidence = local(private / "truth/final/evidence.jsonl").read_bytes()
    inventory = json.loads(local(originals / "frames.json").read_bytes())
    frames = {r["frame_id"]: r for r in inventory}
    ids = {p.stem for p in local(reviewed).glob("*.jpg")}
    records = [json.loads(line) for line in evidence.splitlines()]
    rows = [r for r in records if r["frame_id"] in ids or r["page"] == 86]
    all_ids = {r["frame_id"] for r in rows}
    if (len(frames) != len(inventory) or len(ids) != 30 or len(rows) != 31
            or len(all_ids) != 31 or not ids < all_ids
            or sum(r["page"] == 86 for r in rows) != 1):
        raise ValueError("Unexpected cohort")

    def reviews(side):
        labels = json.loads(local(output / (side + "_reviews.json")).read_bytes())
        if set(labels) != all_ids:
            raise ValueError("Incomplete review")
        return labels

    left = reviews("original")
    originals_by_id = {}
    for r in rows:
        key = r["frame_id"]
        if (not re.fullmatch("[a-f0-9]{64}", key) or key != r["source_sha256"]
                or r["country"] != "RO" or any(r[k] != v for k, v in frames[key].items())):
            raise ValueError("Invalid original identity")
        data = checked_bytes(originals / "images" / (key + ".jpg"), key)
        originals_by_id[key] = read_review(left[key], inspect_image(data, r))

    right = reviews("rendered")
    results = []
    for r in rows:
        key = r["frame_id"]
        photo = key + ".jpg"
        parent = checked_bytes(p1 / photo, r["render_sha256"])
        control = r["page"] == 86
        version = r if control else r["alternate"]
        box = r["synthetic"]["source_bbox"]
        if version["synthetic"]["source_bbox"] != box:
            raise ValueError("Different source crop")
        data = parent if control else checked_bytes(reviewed / photo, version["render_sha256"])
        source = originals_by_id[key]
        target = read_review(right[key], inspect_image(data, r))
        label, reason = decision(source, target)
        item = dict(frame_id=key, page=r["page"], render_sha256=version["render_sha256"],
                    p1_sha256=r["render_sha256"], source_bbox=box, original=source,
                    rendered=target, decision=label, reason=reason,
                    independent_families=[d["family"] for d in r["original_independent"]
                                          if d["association"] == "replacement_parent"],
                    verified_truth=False, training_eligible=False)
        if control:
            negative_control = item
        else:
            results.append(item)
    return dict(rows=results, negative_control=negative_control,
                counts=dict(Counter(r["decision"] for r in results)),
                evidence_sha256=hashlib.sha256(evidence).hexdigest(),
                provenance="AI crop review + uncalibrated template cross-check, not human truth",
                confidence_policy="agreement 0.9, disagreement 0.75, unresolved meaning 0")


if __name__ == "__main__":
    base = Path(__file__).absolute().parents[2]
    report = run(base)
    dest = local(base / "rc11-private/rc12/semantics.json")
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if dest.exists():
        if json.loads(dest.read_bytes()) != report:
            raise ValueError("Different existing result, refusing to overwrite")
    else:
        with dest.open("x", encoding="utf8") as stream:
            stream.write(payload)
    print(report["counts"], report["negative_control"]["decision"])
