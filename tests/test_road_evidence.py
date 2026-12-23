import sys, unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import road_evidence as road


class RoadEvidence(unittest.TestCase):
    def test_virtual_video_keeps_version_and_clip(self):
        from unittest.mock import patch
        im = Image.new("RGB", (40, 40))
        with patch("source_frames.reader") as reader, patch("perception_objects.read_image", return_value=(None,im,None)):
            r = reader.return_value
            r.source_id.return_value = "k"
            path = "/a.mp4/.ad-ref-v1/stamp/0/k_0000000000.jpg"
            self.assertEqual(list(road.neighbors(path, im)), [(1,im)])
            r.video_ref.assert_called_once_with("/a.mp4", "stamp", 1, "k_0000000001.jpg")

    def test_lamp_and_detached(self):
        car = [(0, 0, 120, 120)]
        self.assertTrue(road.attached((10, 40, 30, 60), car))
        self.assertFalse(road.attached((10, 115, 30, 135), car))

    def test_outline(self):
        im = Image.new("RGB", (240, 180), "gray")
        d = ImageDraw.Draw(im)
        box = (35, 95, 96, 156)
        d.polygon([(65, 95), (35, 155), (95, 155)], fill="red")
        self.assertFalse(road.triangle(im, box))
        d.polygon([(65, 110), (48, 147), (82, 147)], fill="gray")
        self.assertTrue(road.triangle(im, box))

    def test_shadow_not_hump(self):
        im = Image.new("RGB", (640, 360), "gray")
        ImageDraw.Draw(im).rectangle((0, 208, 640, 261), fill="black")
        self.assertIsNone(road.kind(road.structure(im), np.ones((2, 14))))
        self.assertFalse(road.blocks(im))

    def test_neighbors_stay_in_sequence(self):
        with TemporaryDirectory() as d:
            p = Path(d)
            im = Image.new("RGB", (50, 50))
            for name in ["drive_000015", "other_000009", "drive_000020"]:
                im.save(p / (name + ".jpg"))
            im.resize((20, 30)).save(p / "drive_000009.jpg")
            self.assertEqual([i for i, _ in road.neighbors(str(p / "drive_000010.jpg"), im)], [5])
            self.assertEqual(list(road.neighbors("source.avi", im)), [])

    def test_no_context(self):
        self.assertIsNone(road.triangle_track(None, (1, 2, 30, 32), []))
        with self.assertRaises(ValueError):
            road.verify(None, [], [], [[]])

    def test_unrelated_preserved(self):
        rows = [[dict(label="锥桶")]]
        road.verify(SimpleNamespace(cfg={"labels": [road.TRI]}), [None], [{}], rows)
        self.assertEqual(rows, [[dict(label="锥桶")]])

    def test_sign_without_pavement_does_not_admit(self):
        from unittest.mock import patch

        im = Image.new("RGB", (640, 360), "gray")
        rows = [[dict(label=road.BUMP, score=0.98)]]
        with patch.object(road, "hump_sign", return_value=True), patch.object(
            road, "contrasts", return_value=np.ones((1, 2, 14))
        ):
            road.verify(
                SimpleNamespace(cfg={"labels": [road.BUMP]}), [im], [{"path": "/empty.jpg"}], rows
            )
        self.assertEqual(rows, [[]])

    def test_no_temporal_fallback_to_single_frame(self):
        from unittest.mock import patch

        scores = np.zeros((1, 2, 14))
        scores[:, :, 0] = 0.9
        rows = [[dict(label=road.BUMP, score=0.99)]]
        candidate = dict(ramp=False, wide=True, edge=False, diagonal=True, level=45)
        with patch.object(road, "structure", return_value=candidate), patch.object(
            road, "contrasts", return_value=scores
        ):
            road.verify(
                SimpleNamespace(cfg={"labels": [road.BUMP]}),
                [Image.new("RGB", (640, 360))],
                [{"path": "single.jpg"}],
                rows,
            )
        self.assertEqual(rows, [[]])
