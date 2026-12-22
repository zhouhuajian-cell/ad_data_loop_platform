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


class LocalBump(unittest.TestCase):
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
        road_evidence.verify(m, [self.image], [{"path": "/no-neighbors.jpg"}], rows)
        self.assertEqual(rows[0][0]["scale"], "local-rubber")
