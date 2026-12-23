"""Regression checks for pre-sampled frames and off-axis rubber strips."""

import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import modular_bump as bump
import road_evidence
import bump_context


class LocalBump(unittest.TestCase):
    def test_generic_views_require_structural_corroboration(self):
        scores = (.17,.19,.165)
        margins = (.01,.02,.006)
        self.assertTrue(bump.supported_generic_band(scores,margins,(52,)))
        self.assertFalse(bump.supported_generic_band(scores,margins,(29,)))
        self.assertFalse(bump.supported_generic_band(scores,(.02,.02,-.001),(52,)))
        self.assertFalse(bump.supported_generic_band((.17,.19,.15),margins,(52,)))

    def setUp(self):
        self.image = Image.new("RGB", (960, 540), (110, 110, 110))
        draw = ImageDraw.Draw(self.image)
        for i in range(14):
            x, y = 700 + 18 * i, 304 + 3 * i
            draw.polygon(
                [(x, y), (x + 18, y + 3), (x + 18, y + 12), (x, y + 9)],
                fill="black" if i % 2 else "yellow",
            )

    def test_side_and_mirror(self):
        for im in (self.image, self.image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)):
            chains = bump.pattern(im)
            self.assertGreaterEqual(chains[0][0], 5)
            self.assertTrue(any(bump.band(im.crop(b)) for b in bump.views(*im.size)))

    def test_solid_shadow_not_a_module(self):
        im = Image.new("RGB", (960, 540), "gray")
        ImageDraw.Draw(im).polygon(
            [(0, 270), (960, 350), (960, 395), (0, 315)], fill="black"
        )
        self.assertFalse(bump.pattern(im))
        self.assertFalse(any(bump.band(im.crop(b)) for b in bump.views(*im.size)))

    def test_local_recheck_is_required(self):
        def negatives(model, crops):
            for _ in crops:
                yield 0.20, -0.03, 9

        with patch.object(bump, "scores", negatives):
            self.assertEqual(bump.detect(None, [self.image], Counter()), {})

    def test_one_frame_survives_temporal_gate(self):
        def positives(model, crops):
            for _ in crops:
                yield 0.20, 0.03, 1

        with patch.object(bump, "scores", positives):
            rows = [[bump.detect(None, [self.image], Counter())[0]]]
        m = SimpleNamespace(cfg={"labels": ["减速带"]})
        with patch.object(bump_context, "margins", return_value=(0.03, 0.02)):
            road_evidence.verify(m, [self.image], [{"path": "/no-neighbors.jpg"}], rows)
        self.assertEqual(rows[0][0]["scale"], "local-rubber")
        self.assertEqual(rows[0][0]["verification"], "road-context")

    def test_recovery_only_fills_empty_frames(self):
        primary = (10,300,280,390)
        weaker = (300,310,600,410)
        peak = (55,100,30,7,.15)
        for present in (True,False):
            boxes = [weaker,primary] if present else [weaker]
            windows = [(box,self.image.crop(box)) for box in boxes]
            views = [(.19,.02,2),(.165,.01,2)]
            if present:
                views.extend([(.165,.02,1)]*2)
            scores = [iter([(.19,.02,2),(.165,.02,1)][:len(boxes)]),iter(views)]
            patterns = [SimpleNamespace(result=lambda: [])]
            with patch.object(bump,"active_windows",return_value=windows), \
                    patch.object(bump,"band",return_value=[peak]), \
                    patch.object(bump,"scores",side_effect=scores):
                row = bump._detect(None,[self.image],Counter(),patterns)[0]
            self.assertEqual(row["box"],primary if present else weaker)

    def test_flat_white_dashes_have_no_dark_lip(self):
        im = Image.new("RGB", (480, 216), (90, 90, 90))
        for x in range(0, 480, 60):
            ImageDraw.Draw(im).rectangle((x, 91, x + 32, 102), fill="white")
        self.assertLess(bump_context.relief(im, (0, 0, *im.size)), 12)

    def test_gore_stripes_and_border(self):
        im = Image.new("RGB", (480, 216), (70, 70, 70))
        d = ImageDraw.Draw(im)
        d.line((110, 0, 220, 215), fill="white", width=5)
        for y in range(5, 210, 24):
            d.line((125 + y // 2, y, 260 + y // 2, y + 10), fill="white", width=8)
        self.assertTrue(bump_context.painted_hatching(im, (0, 0, *im.size)))

    def test_curb_cannot_reenter_through_generic_fallback(self):
        m = SimpleNamespace(cfg={"labels": ["减速带"]})
        rows = [
            [
                dict(
                    label="减速带",
                    scale="local-rubber",
                    structure="modular-band",
                    box=(690, 292, 958, 366),
                )
            ]
        ]
        with patch.object(
            bump_context, "margins", return_value=(0.03, -0.06)
        ), patch.object(road_evidence, "contrasts", side_effect=AssertionError):
            road_evidence.verify(m, [self.image], [{"path": "/frame.jpg"}], rows)
        self.assertEqual(rows, [[]])
