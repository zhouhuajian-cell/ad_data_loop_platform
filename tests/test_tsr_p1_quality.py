import unittest

import cv2
import numpy as np

from tools.tsr_p1_quality import inspect_edit


class Quality(unittest.TestCase):
    def setUp(self):
        self.orig = np.full((160, 160, 3), 78, np.uint8)
        self.sign = np.full((120, 120, 3), 38, np.uint8)
        cv2.putText(self.sign, "80", (10, 82), 0, 2.4, (220,)*3, 7)
        self.asset = cv2.cvtColor(self.sign, cv2.COLOR_BGR2BGRA)
        self.obj = dict(bbox=[20, 20, 140, 140], source_bbox=[19, 21, 139, 141],
                        shape="square", material="example.png")

    def check(self, patch, reason=None):
        frame = self.orig.copy()
        frame[20:140, 20:140] = patch
        jpg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])[1]
        out = inspect_edit(self.orig, cv2.imdecode(jpg, 1), self.obj, self.asset)
        if reason:
            self.assertIn(reason, out["reasons"], out)
            self.assertFalse(out["accepted"])
        else:
            self.assertTrue(out["accepted"], out)

    def test_clean(self):
        self.check(self.sign)
        matrix = np.float32([[.91, .04, 4], [-.05, .98, 6], [.0004, -.0003, 1]])
        patch = cv2.warpPerspective(self.sign, matrix, (120, 120))
        self.check(cv2.convertScaleAbs(cv2.GaussianBlur(patch, (7, 7), 1.5),
                                       alpha=.72, beta=26))

    def test_failures(self):
        self.check(78, "almost_unchanged")
        self.check(160, "texture_loss")
        self.check(255-self.sign, "structure_mismatch")
        self.check(cv2.rectangle(self.sign.copy(), (0, 0), (119, 119),
                                 (255,)*3, 10), "bright_halo")
        patch = self.sign.copy()
        patch[40:78] = 38
        self.check(patch, "broken_band")
        self.obj["bbox"] = [20, 20, 140, 60]
        self.check(self.sign, "severe_deformation")

    def test_invalid(self):
        self.asset[:, :, 3] = 0
        self.check(self.sign, "insufficient_asset")
        self.obj["bbox"] = [-1, 0, 10, 10]
        self.check(self.sign, "invalid_input")

    def test_alpha_shapes(self):
        for shape in ("circle", "triangle"):
            self.obj["shape"] = shape
            mask = np.zeros((120, 120), np.uint8)
            if shape == "circle":
                cv2.circle(mask, (60, 60), 60, 255, -1)
            else:
                cv2.fillConvexPoly(mask, np.int32([[60, 0], [0, 119], [119, 119]]), 255)
            self.asset[:, :, 3] = mask
            self.orig[:] = 250
            self.check(np.where(mask[:, :, None] > 0, self.sign, 250))

    def test_external_halo(self):
        frame = np.full_like(self.orig, 255)
        frame[20:140, 20:140] = self.sign
        decoded = cv2.imdecode(cv2.imencode(".jpg", frame)[1], 1)
        result = inspect_edit(self.orig, decoded, self.obj, self.asset)
        self.assertIn("bright_halo", result["reasons"])
