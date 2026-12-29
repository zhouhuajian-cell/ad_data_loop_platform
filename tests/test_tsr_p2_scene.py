import copy
import unittest

import cv2
import numpy as np

from tools import tsr_p2_scene as scene
from tools.tsr_p2_observe import delta_in_neighbors, mask_original


def example(kind="built_up", symbol="speed_limit_100"):
    scores = dict(built_up=.1, open_road=.1, divided_fast=.1,
                  work_zone=.06, junction=.08, access=.07, unclear=.4)
    scores[kind] = .15
    m = dict(crosswalk=0., zebra=0., traffic_light=0., sidewalk=0., pedestrian_area=0.,
             guard_rail=0., barrier=0., building=0., road=.15, vegetation=.06, tunnel=0., parking=0.)
    if kind == "built_up":
        m.update(building=.065, sidewalk=.012)
    if kind == "divided_fast":
        m.update(barrier=.035, guard_rail=.034)
    if kind == "open_road":
        m.update(vegetation=.32)
    box = [17, 16, 40, 40]
    raw = dict(frame=dict(frame_id="f"*64, country="RO", width=128, height=64,
                          targets=[dict(target_id="target", box=box, usable=True),
                                   dict(target_id="other", box=[64, 8, 96, 44], usable=False)]),
               objects=[dict(target_id="target", source_bbox=box, bbox=[16, 16, 42, 42],
                             **{"class": symbol})])
    e = dict(siglip=dict(scores), clip=dict(scores), mapillary=m,
             judge=dict(street=[{kind: .88, "unclear": .12}]*2,
                        sign=[dict(speed_limit=.92, other=.08)]*2),
             independent=[dict(box=box, score=.7, family="speed_limit")],
             delta=[dict(target_id="other", pixels=8, core_pixels=0)])
    return raw, e


class ContextTests(unittest.TestCase):
    def test_streets_and_speed(self):
        for kind, speed, expected in (("built_up", 100, "high_in_town"), ("built_up", 50, "speed_context"),
                                      ("open_road", 120, "high_on_open_road"),
                                      ("divided_fast", 25, "low_on_divided"),
                                      ("divided_fast", 130, "speed_needs_context")):
            rec, e = example(kind, "speed_limit_" + str(speed))
            row = scene.classify_record(rec, e)
            self.assertEqual(row["reason"], expected)
            self.assertFalse(row["training_eligible"])
            self.assertEqual(row["coverage"]["status"], "missing_truth")

    def test_uncertain_or_conflicting_evidence(self):
        rec, e = example()
        e["clip"]["divided_fast"] = .16
        e["judge"]["street"] = [dict(open_road=.95, built_up=.05),
                                dict(open_road=.15, built_up=.85)]
        r = scene.classify_record(rec, e)
        self.assertEqual((r["scene"]["label"], r["status"]), ("unclear", "review"))
        e["clip"]["divided_fast"] = float("nan")
        with self.assertRaises(ValueError):
            scene.classify_record(rec, e)
        with self.assertRaises(ValueError):
            scene.stable([{"a": 1.0}, {"a": True}])
        rec["frame"]["country"] = "DE"
        with self.assertRaises(ValueError):
            scene.classify_record(rec, e)

    def test_non_speed_and_replacement_context(self):
        rec, e = example(symbol="ro_road_sign_g01")
        self.assertEqual(scene.classify_record(rec, e)["reason"], "check_crossing")
        e["mapillary"]["zebra"] = .004
        self.assertEqual(scene.classify_record(rec, e)["reason"], "visible_crossing")
        rec["objects"][0]["class"] = "ro_road_sign_g09"
        self.assertEqual(scene.classify_record(rec, e)["status"], "review")
        e["independent"][0]["family"] = "crosswalk"
        self.assertEqual(scene.classify_record(rec, e)["reason"], "lost_crossing")
        rec, e = example("divided_fast", "speed_limit_20")
        for model in ("siglip", "clip"):
            e[model]["work_zone"] = .30
        self.assertEqual(scene.classify_record(rec, e)["reason"], "special_zone")
        e["delta"][0]["core_pixels"] = 2
        self.assertEqual(scene.classify_record(rec, e)["reason"], "changed_neighbor")
        e["delta"] = []
        with self.assertRaises(ValueError):
            scene.classify_record(rec, e)

    def test_supplemental_detections_do_not_overwrite(self):
        rec, e = example()
        e["independent"].extend([dict(box=[65, 8, 96, 44], score=.9, family="guide"),
                                 dict(box=[112, 34, 128, 60], score=.6, family="mandatory"),
                                 dict(box=[99, 2, 122, 21], score=.5, family="warning")])
        snapshot = copy.deepcopy(rec)
        row = scene.classify_record(rec, e)
        self.assertEqual(rec, snapshot)
        self.assertEqual(len(row["hints"]["extra"]), 1)
        self.assertEqual(len(row["hints"]["weak"]), 1)
        self.assertEqual(row["coverage"]["remaining_targets"], 1)
        self.assertEqual(row["coverage"]["unresolved"], 2)

    def test_masks_do_not_expose_content_and_deltas_use_control(self):
        rec, _ = example()
        src = np.random.RandomState(2).randint(0, 256, (64, 128, 3), dtype=np.uint8)
        second = src.copy()
        second[16:42, 16:42] = 255
        np.testing.assert_array_equal(mask_original(src, rec), mask_original(second, rec))
        jpeg = cv2.imdecode(cv2.imencode(".jpg", src, [cv2.IMWRITE_JPEG_QUALITY, 95])[1], 1)
        self.assertEqual(delta_in_neighbors(src, jpeg, rec)[0]["pixels"], 0)
        jpeg[20:28, 70:78] = 0
        self.assertGreater(delta_in_neighbors(src, jpeg, rec)[0]["core_pixels"], 0)
