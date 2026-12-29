"""Synthetic unit tests and a separate opt-in, read-only RO snapshot replay."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import copy
import hashlib
import json
from pathlib import Path
import stat
import sys
import unittest

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from rc11_render_guard import assess_render


# The private ledger is only an evaluation reference. Runtime imports none of this.
P1 = "82d679c2646c4ee7c5e2868f740b20e24f6bc26b88aa1c541768b2e5665f1c70"
SPECIAL = "0866cb0d860d716a1f91b35f4b423ec2a2cf431ee7bfdda1d5a96745f6489604"
LEDGER = "942363054b61267d7d34bec5debc7ac3412d4e87669ba572421bc1629125bbe4"
AUDIT = "8d18d2009ee4ff496556e89033962d4d6ad2b5a58da21b7740f674fe4fa35811"


def _require(ok):
    if not ok:
        raise ValueError("unexpected local RO snapshot")


def _checked(path, sha):
    _require(path.resolve(strict=True) == path and path.is_file()
             and not path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    data = path.read_bytes()
    _require(hashlib.sha256(data).hexdigest() == sha)
    return data


def _decode(path, sha):
    im = cv2.imdecode(np.frombuffer(_checked(path, sha), np.uint8), cv2.IMREAD_COLOR)
    _require(im is not None and im.shape == (1080, 1920, 3))
    return im


def _manifest(folder, expected):
    rows = json.loads(_checked(folder / "manifest.json", folder.name))["frames"]
    by_id = {row["frame_id"]: row for row in rows}
    _require(len(rows) == len(by_id) == expected)
    return by_id


def _measure(source, neutral, folder, row, reference):
    sid = row["frame_id"]
    rec = json.loads(_checked(folder / (sid + ".json"), row["json_sha256"]))["record"]
    obj, = rec["objects"]
    _require(rec["frame"]["sha256"] == rec["frame"]["frame_id"] == sid
             and rec["frame"]["country"] == "RO" and rec["quality"]["passed"] is True
             and rec["image_sha256"] == row["image_sha256"] == reference["render_sha256"]
             and obj == reference["synthetic"])
    jpeg = _decode(folder / (sid + ".jpg"), row["image_sha256"])
    extras = dict(measured_source=rec["measured_source"], source_confirmation=rec["source_confirmation"])
    tested = assess_render(source, jpeg, obj, **extras)
    control = assess_render(neutral, jpeg, obj, **extras)
    placebo = assess_render(source, neutral, obj, **extras)
    # RC10M supplies a generic source name and no independent original confirmation.
    live = {k: obj[k] for k in ("source_bbox", "bbox", "shape", "scene_shape", "class", "material")}
    live["orig_class"] = "traffic sign"
    limited = assess_render(source, jpeg, live)
    # Recognizable delivered assets are a synthetic check of the source motif only.
    probe = dict(live, source_bbox=live["bbox"])
    motif = assess_render(jpeg, jpeg, probe)["pattern"] is not None
    stats = Counter(n=1, hold=int(tested["advice"] == "hold"),
                    live_hold=int(limited["advice"] == "hold"),
                    jpeg95_hold=int(control["advice"] == "hold"),
                    changed_reasons=int(tested["reasons"] != control["reasons"]),
                    pattern=int("source_pattern" in tested["source_cues"]),
                    comparable=int((tested["exposure"] or {}).get("comparable", False)),
                    neutral_exposure=int("blue_white_overexposure" in placebo["reasons"]),
                    jpeg95_exposure=int("blue_white_overexposure" in control["reasons"]),
                    original_detection=int("source_confirmation" in tested["source_cues"]),
                    detected_loss=int("source_confirmation" in tested["source_cues"]
                                      and "crossing_loss_risk" in tested["reasons"]),
                    live_loss=int("crossing_loss_risk" in limited["reasons"]),
                    both=int({"crossing_loss_risk", "blue_white_overexposure"} <= set(tested["reasons"])))
    stats.update(tested["reasons"])
    if obj["shape"] in ("triangle", "square"):
        positive = obj["class"] in ("ro_road_sign_g01", "ro_road_sign_g02")
        stats["probe_crossing" if positive else "probe_other"] += 1
        stats["probe_hit" if positive else "probe_extra"] += int(motif)
    return tested, stats


def replay():
    home = Path(__file__).resolve().parents[2]
    _require(home == Path.home() / "ADLoop" and home.drive.upper() == "C:")
    base = home / "platform/数据交付"
    private = home / "rc11-private"
    p1, special = base / "RO-890de4a3-P1" / P1, base / "RO-890de4a3-语义复核" / SPECIAL
    manifest, alternate = _manifest(p1, 1060), _manifest(special, 30)
    evidence = [json.loads(s) for s in _checked(private / "truth/final/evidence.jsonl", LEDGER).splitlines()]
    study = json.loads(_checked(private / "render-study/v1/audit.json", AUDIT))["rows"]
    by_id = {r["source"]: r for r in study}
    _require(len(evidence) == len(study) == 1060
             and set(by_id) == set(manifest) == {r["frame_id"] for r in evidence}
             and set(alternate) == {r["frame_id"] for r in evidence if r["alternate"]})

    def worker(ref):
        sid = ref["frame_id"]
        _require(sid == ref["source_sha256"] and len(sid) == 64 and sid.isalnum())
        source = _decode(base / "RO-890de4a3-P2-原标回流/images" / (sid + ".jpg"), sid)
        ok, encoded = cv2.imencode(".jpg", source, [cv2.IMWRITE_JPEG_QUALITY, 95])
        _require(ok)
        neutral = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        main, stats = _measure(source, neutral, p1, manifest[sid], ref)
        alt = _measure(source, neutral, special, alternate[sid], ref["alternate"]) if sid in alternate else None
        # Compare only after computing all signals from actual package records.
        prior = by_id[sid]
        _require(prior["crossing"] == ("lost_crossing" in ref["scene"]["flags"]))
        stats["broad_warning"] = int(bool(prior["main"]["flags"]))
        delta = {"p1": stats, "p1_" + prior["shape"]: stats,
                 "prior_loss" if prior["crossing"] else "outside_prior_loss": stats}
        if alt:
            alt[1]["broad_warning"] = int(bool(prior["alt"]["result"]["flags"]))
            delta.update(parents=stats, special=alt[1])
            delta["special_" + ref["alternate"]["synthetic"]["shape"]] = alt[1]
        return delta, ref["page"], main, prior["crossing"]

    cv2.setNumThreads(1)
    result = {}
    extra = {}
    with ThreadPoolExecutor(4) as pool:
        for groups, page, row, lost in pool.map(worker, evidence):
            for label, counts in groups.items():
                result.setdefault(label, Counter()).update(counts)
            if not lost and row["reasons"]:
                extra[page] = dict(reasons=row["reasons"], cues=row["source_cues"])
            if page == 86:
                result["example"] = row
    result["extra_holds"] = extra
    result["pins"] = dict(p1=P1, special=SPECIAL, ledger=LEDGER, audit=AUDIT)
    result["code_sha256"] = hashlib.sha256((Path(__file__).resolve().parents[1]
                                          / "tools/rc11_render_guard.py").read_bytes()).hexdigest()
    result["versions"] = dict(opencv=cv2.__version__, numpy=np.__version__, python=sys.version.split()[0])
    print(json.dumps(result, indent=2, allow_nan=False))


def _object(**fields):
    obj = {"bbox": [0, 0, 96, 96], "source_bbox": [0, 0, 96, 96], "shape": "square",
           "orig_class": "traffic sign", "class": "ro_road_sign_g66"}
    return dict(obj, **fields)


def _panel(white=210, blue=(170, 75, 15)):
    a = np.full((96, 96, 3), blue, np.uint8)
    a[26:70, 26:70] = white
    return a


def _walker():
    a = np.full((96, 96, 3), (180, 70, 20), np.uint8)
    cv2.fillConvexPoly(a, np.int32([[48, 5], [91, 86], [5, 86]]), (210, 210, 210))
    cv2.circle(a, (47, 25), 4, (20, 20, 20), -1)
    for a0, a1 in [((47, 32), (49, 53)), ((47, 32), (35, 46)), ((47, 32), (61, 46)),
                   ((49, 52), (38, 75)), ((49, 52), (59, 75))]:
        cv2.line(a, a0, a1, (19, 19, 19), 4)
    for x in range(20, 78, 14):
        cv2.line(a, ((x * 4 + 48) // 5, 66), (x, 81), (22, 22, 22), 4)
    return a


class RenderGuardTests(unittest.TestCase):
    def test_white_and_blue_same_sites(self):
        result = assess_render(_panel(), _panel(250), _object())
        self.assertEqual(result["advice"], "hold")
        self.assertEqual(result["reasons"], ["blue_white_overexposure"])
        self.assertEqual(result["exposure"]["paired"][0]["white"], 210)
        self.assertEqual(result["exposure"]["paired"][1]["highlights"], 1)
        self.assertFalse(result["semantic_verified"])

    def test_exposure_needs_all_three_signals(self):
        for before, after in [(_panel(230), _panel(250)), (_panel(205), _panel(242)),
                              (_panel(), _panel(250, (205, 115, 58)))]:
            result = assess_render(before, after, _object())
            self.assertTrue(result["exposure"]["comparable"])
            self.assertEqual(result["advice"], "no_signal")

    def test_no_shared_white_or_blue_background(self):
        a = np.full((96, 96, 3), (165, 75, 15), np.uint8)
        b = a.copy()
        a[20:76, 10:42] = 202
        b[20:76, 52:84] = 255
        for source, jpeg in [(a, b), (_panel(200, (60, 100, 10)), _panel(252)),
                             (np.full_like(a, 165), np.full_like(a, 255))]:
            result = assess_render(source, jpeg, _object())
            self.assertFalse(result["exposure"]["comparable"])
            self.assertFalse(result["reasons"])

    def test_ignore_border_and_neighbor(self):
        a = np.zeros((96, 192, 3), np.uint8)
        a[:, :96] = _panel()
        b = np.full_like(a, 252)
        b[5:91, 5:91] = a[5:91, 5:91]
        self.assertFalse(assess_render(a, b, _object())["reasons"])
        self.assertIsNone(assess_render(_panel(), _panel(254), _object(shape="circle"))["exposure"])

    def test_source_only_and_correct_material_identity(self):
        src = _walker()
        result = assess_render(src, _panel(252), _object())
        self.assertEqual(result["source_cues"], ["source_pattern"])
        self.assertIn("crossing_loss_risk", result["reasons"])
        self.assertIn("blue_white_overexposure", result["reasons"])
        obj = _object(material="ro_road_sign_g02.png")
        del obj["class"]
        same = assess_render(src, src, obj)
        self.assertEqual(same["advice"], "no_signal")
        self.assertFalse(same["semantic_verified"])
        self.assertFalse(assess_render(_panel(), src, _object())["source_cues"])

    def test_triangle_outline_is_not_a_walker(self):
        source = np.full((96, 96, 3), (180, 70, 20), np.uint8)
        cv2.fillConvexPoly(source, np.int32([[48, 5], [91, 86], [5, 86]]), (210, 210, 210))
        self.assertFalse(assess_render(source, source, _object())["source_cues"])
        cv2.line(source, (48, 30), (48, 74), (20, 20, 20), 5)
        self.assertFalse(assess_render(source, source, _object())["source_cues"])

    def test_fallback_original_class_and_unknown_assets(self):
        a = _panel()
        for key in ("orig_class", "source_class", "detected_as"):
            obj = _object(**{key: "crosswalk"})
            self.assertEqual(assess_render(a, a, obj)["source_cues"], [key])
            for material in ("ro_road_sign_g01.png", "custom.png"):
                obj["material"] = material
                row = assess_render(a, a, obj)
                self.assertEqual(row["replacement"], "conflict")
                self.assertEqual(row["reasons"], ["crossing_replacement_unknown"])
            del obj["class"]
            self.assertEqual(assess_render(a, a, obj)["replacement"], "unknown")

    def test_bound_independent_detection(self):
        a = np.zeros((96, 192, 3), np.uint8)
        confirmation = dict(category=6, box=[0, 0, 96, 96], iou=.91, conf=.60)
        res = assess_render(a, a, _object(), source_confirmation=confirmation)
        self.assertEqual(res["source_cues"], ["source_confirmation"])
        self.assertEqual(res["reasons"], ["crossing_loss_risk"])
        for changes in (dict(conf=.34), dict(category=0), dict(iou=.49), dict(box=[96, 0, 192, 96])):
            row = assess_render(a, a, _object(), source_confirmation=dict(confirmation, **changes))
            self.assertFalse(row["source_cues"])

    def test_output_checks_never_supply_source_identity_or_get_modified(self):
        a = _panel()
        a.flags.writeable = False
        obj = _object(square_qc=dict(class_id=6, confidence=.99), qc3_check=dict(route="hold"),
                      rc10m_check=dict(matched=False), frame_qc="unchecked", semantic_verified=False)
        saved = copy.deepcopy(obj)
        result = assess_render(a, a, obj)
        self.assertFalse(result["source_cues"])
        self.assertNotIn("passed", result)
        self.assertEqual(obj, saved)
        self.assertTrue(np.array_equal(a, _panel()))
        json.dumps(result, allow_nan=False)

    def test_input_errors_keep_original_without_inventing_loss(self):
        a = _panel()
        for args in [(a, a[:64], _object()), (a, a, _object(bbox=[-1, 0, 16, 16])),
                     (a, a, _object(bbox=[False, 0, 96, 96])),
                     (a, a, _object(source_bbox=[0, 0, 4, 8])),
                     (a, a, _object(bbox=[0, 0, float("nan"), 96]))]:
            result = assess_render(*args)
            self.assertEqual(result["advice"], "hold")
            self.assertNotIn("crossing_loss_risk", result["reasons"])
        for invalid in [True, 1.2, float("nan")]:
            evidence = dict(category=6, box=[0, 0, 96, 96], iou=.81, conf=invalid)
            row = assess_render(a, a, _object(), source_confirmation=evidence)
            self.assertEqual(row["reasons"], ["invalid_source_confirmation"])

    def test_bad_optional_proof_does_not_mask_independent_signals(self):
        row = assess_render(_walker(), _panel(252), _object(), source_confirmation={})
        self.assertEqual(set(row["reasons"]), {"invalid_source_confirmation",
                                                "crossing_loss_risk", "blue_white_overexposure"})
        self.assertEqual(row["source_cues"], ["source_pattern"])

    def test_red_warning_sign_and_nested_non_crossing(self):
        sign = np.full((96, 96, 3), 143, np.uint8)
        cv2.fillConvexPoly(sign, np.int32([[48, 0], [95, 93], [0, 93]]), (20, 10, 145))
        obj = _object(shape="triangle", **{"class": "warning_steep"})
        self.assertFalse(assess_render(sign, sign, obj)["source_cues"])
        inset = cv2.resize(_walker(), (64, 64))
        mask = np.zeros((64, 64), np.uint8)
        cv2.fillConvexPoly(mask, np.int32([[32, 1], [63, 58], [0, 58]]), 255)
        sign[22:86, 16:80][mask > 0] = inset[mask > 0]
        result = assess_render(sign, sign, obj)
        self.assertIn("source_pattern", result["source_cues"])
        self.assertEqual(result["reasons"], ["crossing_loss_risk"])

    def test_jpeg_sizes_and_negative_patterns(self):
        samples = [(_walker(), True)]
        for label in ("P", "60", "H", "!"):
            sample = np.full((96, 96, 3), (164, 69, 17), np.uint8)
            cv2.putText(sample, label, (8, 75), cv2.FONT_HERSHEY_SIMPLEX, 2, (234, 234, 234), 7)
            samples.append((sample, False))
        for span in (24, 32, 40, 56, 96, 140):
            box = [0., 0., float(span), float(span)]
            obj = _object(source_bbox=box, bbox=box)
            for base, expected in samples:
                a = cv2.resize(base, (span, span))
                for quality in (70, 85, 95):
                    ok, enc = cv2.imencode(".jpg", a, [cv2.IMWRITE_JPEG_QUALITY, quality])
                    self.assertTrue(ok)
                    jpeg = cv2.imdecode(enc, cv2.IMREAD_COLOR)
                    self.assertEqual(bool(assess_render(jpeg, jpeg, obj)["pattern"]), expected)
                    self.assertFalse(assess_render(a, jpeg, obj)["exposure"]["warning"])


if __name__ == "__main__":
    if sys.argv[1:] == ["--replay"]:
        replay()
    else:
        unittest.main()
