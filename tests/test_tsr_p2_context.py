import unittest
import numpy as np

from tools.tsr_p2_context import allowed, road_context, panel_profile, holdout
from tools.tsr_p2_layout import layout


def setting(label, **changes):
    row = dict(visible=True, signal=False, crossing=False, access=False, junction=False,
               votes=[[label, .017], [label, .025]], work_zone=False, label=label)
    row.update(changes)
    return row


class ContextTests(unittest.TestCase):
    def test_left_barrier_and_roadside_rail(self):
        rec = dict(frame=dict(width=200, height=100), objects=[dict(source_bbox=[120, 20, 132, 40])])
        mask = np.zeros((100, 200), dtype=np.int64)
        mask[42:85, 35:175] = 13
        mask[42:85, 175:185] = 4
        first = setting("divided_fast")
        def infer(mask):
            p = dict(layout(mask, rec), sidewalk=0., pedestrian_area=0., building=.01,
                     vegetation=.13)
            return road_context(first, dict(pixels=p, clip={"motorway": .25}, siglip={"motorway": .14}))
        self.assertEqual(infer(mask)["label"], "unclear")
        mask[42:85, 26:35] = 4
        self.assertEqual(infer(mask)["label"], "divided_fast")
        first["work_zone"] = True
        self.assertEqual(infer(mask)["label"], "unclear")

    def test_speed_context_and_ordering(self):
        def options(label, n, **kwargs):
            return allowed(dict(family="speed", number=n), setting(label, **kwargs))
        self.assertEqual(options("built_up", 50), ["speed_limit_30"])
        self.assertEqual(options("built_up", 30, crossing=True), [])
        self.assertEqual(options("divided_fast", 50), [])
        self.assertEqual(options("open_road", 90, work_zone=True), [])
        self.assertEqual(options("open_road", 90, access=True), [])
        self.assertEqual(options("unclear", 50), [])
        self.assertEqual(options("divided_fast", 100), ["speed_limit_80", "speed_limit_90"])
        self.assertEqual(allowed(dict(family="route", number=50), setting("built_up")), [])

    def test_ambiguous_values_and_other_signs(self):
        row = dict(sign="speed_limit", hints=dict(family="speed_limit"))
        rec = dict(objects=[dict(shape="circle")])
        vote = dict(family="speed", number="50", number_margin=.02)
        profile = panel_profile(row, rec, dict(siglip=vote, clip=dict(vote, number="30"), colors={}))
        self.assertIsNone(profile["number"])
        self.assertFalse(allowed(profile, setting("open_road")))
        rec["objects"][0]["shape"] = "square"
        profile = panel_profile(row, rec, dict(siglip=vote, clip=vote, colors=dict(green=.47, blue=.1)))
        self.assertEqual(profile["family"], "route")
        self.assertFalse(allowed(profile, setting("divided_fast")))

    def test_cannot_reuse_reference_as_holdout(self):
        with self.assertRaises(ValueError):
            holdout({}, [], [])
