import unittest
from unittest.mock import patch

import cv2
import numpy as np

from tools.tsr_square_defects import detect_defects


def jpeg(im):
    ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 95])
    assert ok
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


class SquareDefects(unittest.TestCase):
    def setUp(self):
        self.old = np.full((120, 160, 3), 90, np.uint8)
        self.new = self.old.copy()
        self.new[20:100, 40:120] = (220, 60, 20)
        self.obj = dict(
            source_bbox=[40, 20, 120, 100],
            bbox=[40.2, 20, 119.9, 100],
            scene_shape="square",
        )

    def check(self, *codes):
        self.assertEqual(
            detect_defects(self.old, jpeg(self.new), self.obj), list(codes)
        )

    def test_clean_and_glyph(self):
        self.check()
        self.new[35:80, 55:100] = 90
        self.new[20:28, 40:120] = (0, 220, 245)
        self.check()

    def test_retained_edge(self):
        self.obj["source_bbox"] = [32, 20, 120, 100]
        self.old[20:100, 32:120] = (0, 220, 245)
        self.new[20:100, 32:40] = (0, 220, 245)
        self.check("yellow_edge_residue")

    def test_split(self):
        self.new[52:68, 40:120] = 90
        self.check("fragmentation_risk")
        self.obj["scene_shape"] = "circle"
        self.check()

    def test_concavity(self):
        self.new[40:80, 40:90] = 90
        self.check("contour_distortion")

    def test_little_evidence(self):
        self.new[:] = self.old
        self.check()
        self.new[20:24, 40:120] = 255
        self.check()

    def test_errors(self):
        self.assertEqual(detect_defects(None, self.new, self.obj), ["invalid_image"])
        self.assertEqual(
            detect_defects(self.old, self.new[:-1], self.obj), ["image_size_mismatch"]
        )
        self.assertEqual(detect_defects(self.old, self.new, {}), ["invalid_object"])
        with patch.object(cv2, "absdiff", side_effect=cv2.error()):
            self.check("defect_analysis_error")
        for box in (None, [1, 2, 3], [0, 0, np.nan, 2], [-1, 0, 4, 4], [4, 4, 4, 5]):
            self.obj["source_bbox"] = box
            self.check("invalid_bbox")

    def test_ring(self):
        self.old[20:100, 40:120] = (0, 220, 245)
        self.new[:] = self.old
        self.new[26:94, 46:114] = (220, 60, 20)
        self.check("yellow_edge_residue")

    def test_small(self):
        self.obj["bbox"] = [40, 20, 52, 32]
        self.new[20:32, 44:48] = 90
        self.check()
