"""Synthetic regression tests and optional read-only aggregation of a completed CPU replay."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import rc11_render_stress as stress


def near_group(ms):
    if ms is None:
        return "new_directory"
    return "within_6s" if ms <= 6000 else "same_directory_farther"


def risk_flags(test):
    if not test["rendered"]:
        return set()
    result = test["guard"]
    flags = set(result["reasons"])
    if result["advice"] == "hold":
        flags.add("hold")
    if flags.intersection(("crossing_loss_risk", "crossing_replacement_unknown")):
        flags.add("crossing_hold")
    return flags


def object_stats(test, group, label):
    stats = Counter(n=1, tries=len(test["attempts"]))
    if not test["rendered"]:
        stats["not_rendered"] = 1
        return stats
    status = test["pixel"]["status"]
    stats.update(rendered=1, neutral_exposure=int(test["neutral_exposure"]),
                 changed_reference=int(test["jpeg_reference"] != test["guard"]["reasons"]),
                 comparable=int((test["guard"]["exposure"] or {}).get("comparable", False)),
                 defect=int(bool(test["defects"])))
    stats[status] += 1
    flags = risk_flags(test)
    stats.update(flags)
    if status == "pixel_clear":
        stats.update("pixel_" + f for f in flags)
        if not test["defects"]:
            stats["pixel_without_defect"] += 1
            stats.update("clean_" + f for f in flags)
    if group["frame_status"] == "pixel_clear":
        stats["frame_pixel_clear"] += 1
        stats.update("frame_pixel_" + f for f in flags)
    photo = test["guard"]["exposure"]
    if photo and photo["comparable"]:
        before, after = photo["colors"]
        dy = after["white"] - before["white"]
        stats["white_up"] += int(dy >= 24)
        stats["highlights_up"] += int(after["highlights"] - before["highlights"] >= .30)
        stats["contrast_up"] += int(dy - after["blue"] + before["blue"] >= 30)
    if label:
        stats["visual_" + label] += 1
        stats.update("visual_" + label + "_" + f for f in flags)
        compatible = test["obj"]["class"] in stress.PEDESTRIAN.get(test["obj"]["shape"], ())
        if label == "other" and compatible:
            stats["potential_added_crossing"] += 1
            stats["added_crossing_hold"] += int("hold" in flags)
            stats["added_crossing_pixel"] += int(status == "pixel_clear")
            stats["added_crossing_clean"] += int(status == "pixel_clear" and not test["defects"])
        if label == "crossing":
            stats["crossing_compatible_asset"] += int(compatible)
            if not compatible:
                stats["crossing_other_asset"] += 1
                stats["crossing_other_asset_held"] += int("crossing_hold" in flags)
                if status == "pixel_clear":
                    stats["crossing_other_pixel"] += 1
                    stats["crossing_other_pixel_held"] += int("crossing_hold" in flags)
                    if not test["defects"]:
                        stats["crossing_other_clean"] += 1
                        stats["crossing_other_clean_held"] += int("crossing_hold" in flags)
    return stats


def frame_stats(group):
    stats = Counter(n=1)
    present = [t for t in group["targets"].values() if t["rendered"]]
    stats[group["frame_status"]] += 1
    if present:
        flags = set().union(*(risk_flags(t) for t in present))
        stats.update(rendered=1, all_rendered=int(len(present) == len(group["targets"])),
                     neighbor_core=int(bool(group["neighbor_core"])))
        stats.update(flags)
        if group["frame_status"] == "pixel_clear":
            stats["pixel_neighbor_core"] += int(bool(group["neighbor_core"]))
            stats.update("pixel_" + k for k in flags)
            if not any(t["defects"] for t in present):
                stats["pixel_without_defect"] += 1
                stats.update("clean_" + k for k in flags)
    return stats


def tally(records, review):
    frames, objects = defaultdict(Counter), defaultdict(Counter)
    controls, reasons, attempts, pixel, defects = (Counter() for i in range(5))
    paired, visual, engines = Counter(), Counter(), Counter()
    visual_groups = defaultdict(Counter)
    clips, drawings, new_clips, warned_clips = set(), set(), set(), set()
    cautions, distances = Counter(), Counter()
    destination = Counter()
    affected = defaultdict(set)
    for record in records:
        group = record["base"]
        near = record["near"]
        clips.add(near["group"])
        gap = near["p1_ms"]
        cohort = near_group(gap)
        if gap is None:
            new_clips.add(near["group"])
        else:
            for bound in (2000, 6000, 30000):
                distances[str(bound)] += int(gap <= bound)
        for name in (cohort, "all"):
            frames[name].update(frame_stats(group))
        if near["within_ms"] is not None and near["within_ms"] <= 6000:
            frames["within_test_6s"].update(frame_stats(group))
        if record["repair"]:
            frames["repair_parents"].update(frame_stats(group))
            frames["repair"].update(frame_stats(record["repair"]))
        for key, obj in record["objects"].items():
            test = group["targets"][key]
            number = obj["number"]
            stress.require(number not in drawings, "duplicate crop")
            drawings.add(number)
            cue = obj["control"]["cue"] is not None
            label = review.get(number)
            if label:
                for bucket in (visual, visual_groups[obj["shape"]], visual_groups[cohort]):
                    bucket[label] += 1
                    bucket[label + "_pattern"] += int(cue)
            controls.update({k: int(v) for k, v in obj["control"].items() if k != "cue"})
            controls["source_pattern"] += int(cue)
            counts = object_stats(test, group, label)
            for name in (cohort, "all", obj["shape"]):
                objects[name].update(counts)
            attempts.update(v for _, v in test["attempts"])
            if not test["rendered"]:
                reasons[test["stop"]] += 1
            else:
                defects.update(test["defects"])
                pixel[test["pixel"]["reason"].split("_")[0]] += 1
                engines[test["obj"]["renderer"]] += 1
                target = test["obj"]
                if target["class"] in stress.PEDESTRIAN.get(target["shape"], ()):
                    destination["targets"] += 1
                    destination[target["class"]] += 1
                    affected["frames"].add(record["sha256"])
                    if label:
                        destination[label] += 1
                        affected[label + "_frames"].add(record["sha256"])
                    if label == "other":
                        destination["other_without_pattern"] += int(not cue and not test["guard"]["pattern"])
                        destination["other_without_source_hint"] += int(not test["guard"]["source_cues"])
                        destination["other_hold"] += int("hold" in risk_flags(test))
                        if group["frame_status"] == "pixel_clear":
                            affected["other_pixel_frames"].add(record["sha256"])
                            if not any(v.get("defects") for v in group["targets"].values()):
                                affected["other_clean_frames"].add(record["sha256"])
                if "hold" in risk_flags(test):
                    cautions[test["obj"]["class"]] += 1
                    warned_clips.add(near["group"])
            if cue:
                repaired = record["repair"]
                variant = repaired["targets"][key]
                objects["repair_parents"].update(counts)
                objects["repair"].update(object_stats(variant, repaired, label))
                paired["render_" + str(int(test["rendered"])) + str(int(variant["rendered"]))] += 1
                if variant["rendered"]:
                    target = variant["obj"]["class"]
                    stress.require(target in stress.PEDESTRIAN[obj["shape"]], "unexpected retry asset")
                    paired[target] += 1
                    if label:
                        paired["rendered_visual_" + label] += 1
                    if "hold" in risk_flags(test):
                        paired["from_hold"] += 1
                        if (variant["pixel"]["status"] == "pixel_clear" and not variant["defects"]
                                and not risk_flags(variant) and repaired["frame_status"] == "pixel_clear"):
                            paired["from_hold_pixel_no_new_warning"] += 1
    destination.update({k: len(v) for k, v in affected.items()})
    return dict(frames=dict(frames), targets=dict(objects), controls=controls, shape_or_render_stop=reasons,
                crossing_destination=destination,
                all_attempts=attempts, pixel_reasons=pixel, defects=defects, paired=paired, visual=visual,
                engines=engines, visual_groups=dict(visual_groups), directories=len(clips),
                warned_directories=len(warned_clips), new_directories=len(new_clips),
                warning_materials=cautions, p1_within_ms=distances, coverage=len(drawings))


def neighbor_relation(row, group):
    """Separate overlapping proposals from changes clearly outside the rendered footprint."""
    changed = group["neighbor_core"]
    if not changed:
        return None
    boxes = [target["obj"]["bbox"] for target in group["targets"].values() if target["rendered"]]
    ratios = []
    for j in changed:
        x, y, r, b = row["hits"][j]["box"]
        overlap = max(max(0, min(r, u) - max(x, l)) * max(0, min(b, v) - max(y, t))
                      for l, t, u, v in boxes)
        ratios.append(overlap / ((r - x) * (b - y)))
    return "mostly_contained" if min(ratios) >= .80 else "partial" if min(ratios) > 0 else "disjoint"


def read_review(path):
    doc = json.loads(path.read_bytes())
    labels = {}
    for name in ("crossing", "uncertain", "other"):
        numbers = doc[name]
        for i in numbers:
            stress.require(type(i) is int and 1 <= i <= 1449 and i not in labels, "invalid visual index")
            labels[i] = name
    stress.require(set(labels) == set(range(1, 1450)), "incomplete visual labels")
    return labels


def report(name, review_name):
    stress.sandbox()
    stress.require(re.fullmatch("[a-z][a-z0-9-]{0,35}", name), "replay name")
    folder = stress.WORK / name
    stamp = json.loads((folder / "complete.json").read_bytes())
    inputs = json.loads(stress.verified(folder / "inputs.json", stamp["inputs"]))
    for key, pin in dict(guard=stress.GUARD, code=stress.CODE, catalog=stress.CATALOG,
                         scan=stress.SCAN, blind=stress.BLIND, p1=stress.SELECTION).items():
        stress.require(inputs[key] == pin, "replay input changed")
    stress.require(inputs["script"] == stress.sha(Path(stress.__file__).read_bytes()), "script changed")
    files = stamp["records"]
    stress.require(sorted(files) == ["%04d.json" % i for i in range(1, 1252)], "missing record")
    labels = {}
    if review_name:
        stress.require(re.fullmatch("[a-z0-9-]+[.]json", review_name), "review filename")
        path = stress.WORK / review_name
        stress.require(path.resolve(strict=True) == path, "unexpected review link")
        labels = read_review(path)
        inputs["review"] = stress.sha(path.read_bytes())
    records = [json.loads(stress.verified(folder / "records" / f, h)) for f, h in files.items()]
    chosen, expected = stress.snapshot()
    overlaps = Counter()
    for record, (r, near) in zip(records, chosen):
        sid = r["sha256"]
        stress.require(record["sha256"] == sid and record["near"] == near
                       and record["model_checked"] is False and record["training_eligible"] is False,
                       "incorrect source attribution")
        relation = neighbor_relation(r, record["base"])
        if relation:
            overlaps[record["base"]["frame_status"] + "_" + relation] += 1
        for key, obj in record["objects"].items():
            hit = r["hits"][int(key)]
            stress.require(expected[(sid, int(key))] == obj["number"]
                           and obj["shape"] == hit["shape"] and obj["box"] == hit["box"], "target changed")
    summary = tally(records, labels)
    summary["changed_neighbor_overlap"] = overlaps
    stress.require(summary["coverage"] == 1449, "incomplete target coverage")
    inputs["aggregator"] = stress.sha(Path(__file__).read_bytes())
    print(stress.serialize(dict(summary=summary, inputs=inputs, seconds=stamp["seconds"],
                                complete=stress.sha((folder / "complete.json").read_bytes()))))


def sample(number, t, label="candidate"):
    return {"sha256": ("%064x" % number), "excluded": False, "state": label, "hits": [{"usable": True}],
            "path": str(stress.ROOT / "0916-2/vin_device_2M/cam_st_x2f_front/clip" / ("5_%d_1_0.jpg" % t))}


def shot():
    hit = dict(box=[0, 0, 96, 96], usable=True, shape="square", tsr_class="traffic sign", score=.97)
    return dict(sha256="b" * 64, hits=[hit, dict(hit, box=[96, 0, 192, 96], usable=False)])


def fake_backend(render):
    return dict(shape=lambda *_: "square", render=render, load=lambda asset: asset,
                table={"ro_road_sign_g01": "ro_road_sign_g01.png", "ro_road_sign_g02": "ro_road_sign_g02.png"},
                options=lambda *_: (("a%d" % i, "a%d.png" % i) for i in range(7)))


class StressTests(unittest.TestCase):
    def test_exclusion_before_inspection_and_nearest(self):
        blind = {"sha256": "a" * 64}
        p1 = sample(1, 1700000001000)
        first = sample(2, 1700000001500)
        second = sample(3, 1700000009000)
        negative = dict(sample(4, 1700000010000, "negative"))
        del negative["hits"]
        records = stress.separate([blind, p1, first, second, negative], {blind["sha256"]}, {p1["sha256"]})
        self.assertEqual([r for r, _ in records], [first, second])
        self.assertEqual(records[0][1]["p1_ms"], 500)
        self.assertEqual(records[0][1]["within_ms"], 7500)
        self.assertEqual(near_group(records[1][1]["p1_ms"]), "same_directory_farther")

    def test_reject_repeated_identity_and_p1_time(self):
        r = sample(7, 1700000001500)
        for rows, blind, p1 in [([r, r], set(), set()), ([r, sample(8, 1700000001500)], set(), {r["sha256"]}),
                                ([], {"x"}, {"x"})]:
            with self.assertRaises(ValueError):
                stress.separate(rows, blind, p1)

    def test_reject_alternative_source(self):
        record = sample(9, 1700000001500)
        for bad in ("8M", "..", "unrelated"):
            with self.assertRaises(ValueError):
                stress.source_key(dict(record, path=record["path"].replace("2M", bad)))

    def test_shape_change_before_asset_access(self):
        api = fake_backend(lambda *_: self.fail("unexpected renderer"))
        api["shape"] = lambda *_: "unknown"
        _, row = stress.draw_target(api, None, None, shot(), 0, False)
        self.assertEqual(row["stop"], "shape_changed")
        self.assertFalse(row["attempts"])

    def test_original_shape_with_a_previously_edited_neighbor(self):
        source, stage = object(), object()
        api = fake_backend(lambda image, box, asset, shape, neighbors:
                           (image, dict(ok=True, renderer="dry-run", bbox=box)))
        api["shape"] = lambda image, box: "square" if image is source else "unknown"
        image, row = stress.draw_target(api, source, stage, shot(), 0, False)
        self.assertIs(image, stage)
        self.assertTrue(row["rendered"])
        self.assertEqual(set(row["obj"]), {"class", "category", "score", "shape", "scene_shape", "bbox",
                                           "source_bbox", "orig_conf", "orig_class", "renderer",
                                           "material", "projected_points"})

    def test_attempt_limit_and_neighbor_protection(self):
        calls = []

        def refuse(image, box, asset, shape, neighbors):
            calls.append((asset, neighbors))
            return image, dict(ok=False, reason="geometry")

        _, row = stress.draw_target(fake_backend(refuse), None, None, shot(), 0, False)
        self.assertEqual(len(calls), 5)
        self.assertEqual(calls[-1], ("a4.png", [[96, 0, 192, 96]]))
        self.assertFalse(row["rendered"])

    def test_pair_uses_only_a_matching_asset(self):
        calls = []

        def succeed(image, box, asset, shape, neighbors):
            calls.append(asset)
            return image, dict(ok=True, renderer="test", bbox=box)

        _, main = stress.draw_target(fake_backend(succeed), None, None, shot(), 0, False)
        _, paired = stress.draw_target(fake_backend(succeed), None, None, shot(), 0, True)
        self.assertEqual(calls, ["a0.png", "ro_road_sign_g01.png"])
        self.assertEqual(main["obj"]["orig_class"], "traffic sign")
        self.assertEqual(paired["obj"]["class"], "ro_road_sign_g01")

    def test_pixels_preserve_unchecked_and_failure(self):
        img = np.zeros((100, 100, 3), np.uint8)
        api = dict(pixels=lambda *_args, **_kw: (False, {"reason": "Gate1_contour_tiny"}))
        for box, expected in [([-1, 0, 24, 24], "failed"), ([0, 0, 23, 23], "unchecked"),
                              ([0, 0, 90, 90], "failed")]:
            row = stress.pixel_gate(api, img, img, dict(bbox=box, scene_shape="circle"))
            self.assertEqual(row["status"], expected)

    def test_perturbations_do_not_mutate_raw_image(self):
        a = np.full((96, 192, 3), (168, 74, 16), np.uint8)
        a[23:69, 23:69] = 200
        original = a.copy()
        neutral, _ = stress.jpeg95(a)
        result = stress.controls(a, neutral, shot()["hits"])
        self.assertEqual(set(result), {0})
        self.assertFalse(result[0]["neutral"])
        self.assertFalse(result[0]["uniform"])
        self.assertTrue(result[0]["white"])
        self.assertTrue(np.array_equal(a, original))

    def test_neighbor_core_threshold(self):
        a = np.zeros((96, 192, 3), np.uint8)
        b = a.copy()
        b[:, :96] = 100
        b[32, 140] = 23
        self.assertEqual(stress.neighbor_delta(shot()["hits"], {0}, a, b), [])
        b[32, 140] = 24
        self.assertEqual(stress.neighbor_delta(shot()["hits"], {0}, a, b), [1])

    def test_changed_neighbor_is_not_necessarily_a_different_sign(self):
        group = {"neighbor_core": [1], "targets": {"0": dict(rendered=True, obj={"bbox": [0, 0, 96, 96]})}}
        frame = shot()
        self.assertEqual(neighbor_relation(frame, group), "disjoint")
        frame["hits"][1]["box"] = [72, 4, 126, 94]
        self.assertEqual(neighbor_relation(frame, group), "partial")
        frame["hits"][1]["box"] = [15, 14, 38, 40]
        self.assertEqual(neighbor_relation(frame, group), "mostly_contained")

    def test_existing_evidence_and_jpeg_are_not_changed(self):
        raw = np.full((96, 96, 3), (168, 74, 16), np.uint8)
        raw[23:69, 23:69] = 197
        after = raw.copy()
        after[23:69, 23:69] = 254
        jpeg, pin = stress.jpeg95(after)
        obj = stress.object_meta(shot()["hits"][0], [0, 0, 96, 96])
        obj.update(qc3_check={"route": "candidate"}, rc10m_check={"matched": True},
                   square_qc={"decision": "original_pass"}, frame_qc="unchecked")
        before = stress.serialize(obj), stress.sha(raw), stress.sha(jpeg)
        raw.flags.writeable = jpeg.flags.writeable = False
        result = stress.assess_render(raw, jpeg, obj)
        self.assertEqual(result["advice"], "hold")
        self.assertEqual(before, (stress.serialize(obj), stress.sha(raw), stress.sha(jpeg)))
        self.assertEqual(pin, stress.jpeg95(after)[1])

    def test_reverse_direction_counts_frames_once_and_separates_unknown(self):
        guard = dict(advice="no_signal", reasons=[], pattern=None, source_cues=[], exposure=None)
        obj = dict(rendered=True, attempts=[["asset", "ok"]], guard=guard, pixel={"status": "pixel_clear",
                   "reason": "OK"}, jpeg_reference=[], neutral_exposure=False, defects=[],
                   obj={"class": "ro_road_sign_g01", "shape": "square", "renderer": "example"})
        frame = dict(targets={"0": obj, "1": obj, "2": obj}, neighbor_core=[], frame_status="pixel_clear")
        meta = {str(i): dict(number=i + 1, shape="square", control={"cue": None}) for i in range(3)}
        record = dict(base=frame, objects=meta, sha256="a" * 64, repair=None,
                      near=dict(group="example", p1_ms=None, within_ms=None))
        summary = tally([record], {1: "other", 2: "other", 3: "uncertain"})["crossing_destination"]
        self.assertEqual((summary["targets"], summary["frames"]), (3, 1))
        self.assertEqual((summary["other"], summary["other_frames"]), (2, 1))
        self.assertEqual(summary["uncertain"], 1)
        self.assertEqual(summary["other_without_pattern"], 2)
        self.assertEqual(summary["other_hold"], 0)

    def test_frame_and_target_denominators(self):
        guard = dict(advice="hold", reasons=["crossing_replacement_unknown", stress.OVER],
                     exposure={"comparable": True, "colors": [
                         dict(white=205, blue=70, highlights=0.), dict(white=252, blue=72, highlights=1.)]})
        obj = dict(rendered=True, attempts=[["asset", "ok"]], guard=guard, pixel={"status": "pixel_clear"},
                   jpeg_reference=guard["reasons"], neutral_exposure=False, defects=[])
        frame = dict(targets={"0": obj, "1": obj, "2": dict(rendered=False)},
                     neighbor_core=[], frame_status="pixel_clear")
        stats = frame_stats(frame)
        self.assertEqual(stats["hold"], 1)
        self.assertEqual(stats["crossing_hold"], 1)
        self.assertEqual(stats["all_rendered"], 0)
        self.assertEqual(stats["pixel_hold"], 1)
        frame["frame_status"] = "failed"
        self.assertEqual(frame_stats(frame)["pixel_hold"], 0)
        self.assertEqual(object_stats(obj, frame, None)["pixel_hold"], 1)
        self.assertEqual(object_stats(obj, frame, None)["frame_pixel_hold"], 0)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--report"] and len(sys.argv) in (3, 4):
        report(sys.argv[2], sys.argv[3] if len(sys.argv) == 4 else None)
    else:
        unittest.main()
