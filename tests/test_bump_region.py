import csv
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bump_region


class BumpRegionTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv("BUMP_REVIEW_CSV"), "needs source frame storage")
    def test_reviewed_windows(self):
        import json
        import frame_screen as fs

        with open(os.environ["BUMP_REVIEW_CSV"], encoding="utf-8") as stream:
            samples = list(csv.DictReader(stream))
        self.assertEqual(len(samples), 4)
        for sample in samples:
            with self.subTest(frame=sample["frame"]):
                rows = json.loads((fs.job(sample["job_id"]) / "rows.json").read_bytes())
                row = next(r for r in rows if r["sha256"] == sample["sha256"])
                raw, im, _ = fs.read_image(row["path"])
                self.assertEqual(fs.sha(raw), sample["sha256"])
                hits = [h for h in row["hits"] if h["label"] == "减速带"
                        and h.get("scale") == sample["scale"]]
                self.assertTrue(hits)
                bump_region.filter_regions([im], [hits])
                self.assertEqual(bool(hits), bool(int(sample["user_confirmed_speed_bump"])))

    def setUp(self):
        self.im = Image.new("RGB", (1280, 720), "#909090")
        self.draw = ImageDraw.Draw(self.im)
        self.box = (0, 360, 640, 720)

    def test_worn_modules_in_window(self):
        for i in range(12):
            value = 45 if i % 2 else 90
            x = 160 + i * 10
            self.draw.rectangle((x, 530, x+9, 538), fill=(value,)*3)
        self.assertTrue(bump_region.textured_strip(self.im, self.box))
        self.assertFalse(bump_region.textured_strip(self.im, (640, 360, 1280, 720)))
        self.assertFalse(bump_region.textured_strip(self.im, (0, 0, 640, 360)))

    def test_seam_and_crosswalk(self):
        self.draw.rectangle((0, 500, 1240, 507), fill="black")
        for x in range(0, 1280, 80):
            self.draw.rectangle((x, 540, x+40, 600), fill="white")
        self.assertFalse(bump_region.textured_strip(self.im, self.box))

    def test_paint_without_relief(self):
        for x in range(0,640,100):
            self.draw.line((x,360,x+210,710), fill="#ffd060", width=8)
            self.draw.line((x,360,x-210,710), fill="#ffd060", width=8)
        self.assertTrue(bump_region.flat_markings(self.im,self.box,True))
        self.assertTrue(bump_region.lane_pattern(self.im,self.box,True))
        self.draw.rectangle((30,540,610,554),fill="#252525")
        self.assertFalse(bump_region.flat_markings(self.im,self.box,True))

    def test_dashed_lane(self):
        for y in range(380,700,90):
            self.draw.rectangle((275,y,315,y+45),fill="white")
        self.assertTrue(bump_region.flat_markings(self.im,self.box,False))
        self.assertFalse(bump_region.band_supported(True, [-.03,-.01], [.02,.01]))

    def test_pairs_must_repeat_in_perspective(self):
        for i in range(3):
            for x in (280,305):
                a,b=x+i*12,410+i*60
                self.draw.rectangle((a,b,a+14,b+10),fill="white")
            self.assertEqual(bump_region.lane_pattern(self.im,self.box,False), i==2)

    def test_fusion_does_not_reintroduce_rejected_proposals(self):
        rows = [[dict(score=.16, structure="oriented-band")], [], [], []]
        with patch.object(bump_region, "confirm_band", return_value=False), \
             patch.object(bump_region, "textured_strip", side_effect=[True, False]), \
             patch("frame_recall.supplement") as supplement:
            bump_region.fuse(None, [self.im]*4, rows, [True, True, False, False])
            self.assertFalse(any(rows))
            supplement.assert_called_once()
            self.assertEqual(len(supplement.call_args.args[2]), 1)
            self.assertIs(supplement.call_args.args[2][0], rows[2])

    def test_strong_bands_need_consistent_paint_evidence_to_veto(self):
        for strong in (True, False):
            self.assertFalse(bump_region.band_supported(strong, [.02,.01], [-.02,-.01]))
            self.assertTrue(bump_region.band_supported(strong, [.02,.01], [.02,-.01]))
        self.assertTrue(bump_region.band_supported(True, [-.01,-.01], [-.02,.01]))
        self.assertFalse(bump_region.band_supported(False, [-.02,-.01], [.02,.01]))

    def test_independent_side_evidence_only_overrides_paint(self):
        def keep(hit, strong=True, gap=(.02,-.01)):
            return bump_region.band_supported(strong, gap, (-.01,-.02), hit)
        local = dict(scale="local-rubber",strip_contrast=55,verification="neighbor",
                     neighbor_gaps=[.03,-.005])
        self.assertTrue(keep(local))
        self.assertTrue(keep(dict(local,verification="side-extension",side_gaps=[.03,.02])))
        self.assertFalse(keep(dict(local,verification="side-extension",side_gaps=[.03,-.02])))
        self.assertFalse(keep(dict(local,neighbor_gaps=[.03,-.03])))
        self.assertFalse(keep(dict(local,strip_contrast=20)))
        self.assertFalse(keep(dict(local,scale="road-context")))
        self.assertFalse(keep(local,False))
        self.assertFalse(keep(local,gap=(-.04,-.03)))

    def test_only_generic_bump_windows(self):
        keep = [dict(label="减速带", scale=s) for s in ("local-rubber", "context", None)]
        keep.append(dict(label="锥桶", scale="wide"))
        row = keep + [dict(label="减速带", scale=s, box=self.box) for s in ("wide", "road")]
        with patch.object(bump_region, "supported", return_value=False):
            bump_region.filter_regions([self.im], [row])
        self.assertEqual(row, keep)

    def test_raised_crossing_or_striped_hump(self):
        for ramp, wide, diagonal, expected in [
            (True, False, False, True), (False, True, True, True),
            (False, False, True, False), (False, True, False, False),
        ]:
            evidence = dict(ramp=ramp, wide=wide, diagonal=diagonal)
            with patch("road_evidence.structure", return_value=evidence):
                self.assertEqual(bump_region.supported(self.im, self.box), expected)
