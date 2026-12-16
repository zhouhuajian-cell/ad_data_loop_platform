import unittest

import cv2
import numpy as np

from fi_strict_quota import corners, fit, unmatched, render


class TestQuota(unittest.TestCase):
    def setUp(self):
        self.img = np.full((100, 100, 3), 110, np.uint8)
        cv2.circle(self.img, (50, 50), 25, (210, 30, 20), -1)
        cv2.circle(self.img, (50, 50), 9, (230, 230, 230), -1)
        self.asset = np.zeros((51, 51, 4), np.float32)
        cv2.circle(self.asset, (25, 25), 25, (0, 0, 200, 1), -1)
        cv2.circle(self.asset, (25, 25), 10, (250, 250, 250, 1), -1)
        self.box = [25, 25, 76, 76]

    def test_blue_circle_not_stop(self):
        self.assertIsNone(fit(self.img, self.box, "octagon", self.asset))
        self.assertIsNotNone(fit(self.img, self.box, "circle", self.asset))

    def test_triangle_direction(self):
        tri = np.array([[5, 1], [10, 10], [1, 10]], np.int32).reshape(-1, 1, 2)
        self.assertIsNotNone(corners(tri, 3))
        self.assertIsNone(corners(-tri, 3))

    def test_extra_sign(self):
        d = [dict(category="speed_limit", bbox=self.box)]
        self.assertTrue(unmatched(d, [[0, 0, 22, 22]]))
        self.assertFalse(unmatched(d, [self.box]))

    def test_neighbor(self):
        obj = dict(shape="circle", bbox=self.box, **{"class": "mandatory"})
        cls = dict(shape_family="circle", shape="circle", **{"class": "a"})
        result = render(self.img, [obj, obj], [cls], {"a": self.asset}, {"a": 2}, None)
        self.assertEqual(result, "neighbor")

    def test_stop_veto_even_with_square_slot(self):
        points = np.array(
            [
                [39, 24],
                [61, 24],
                [76, 39],
                [76, 61],
                [61, 76],
                [39, 76],
                [24, 61],
                [24, 39],
            ]
        )
        img = np.full_like(self.img, 135)
        cv2.fillConvexPoly(img, points, (12, 16, 181))
        cv2.putText(
            img, "STOP", (30, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.46, (255, 255, 255), 1
        )
        asset = np.full((51, 51, 4), 1, np.float32)
        asset[:, :, :3] = (70, 130, 10)
        for refine in [False, True]:
            self.assertIsNone(fit(img, self.box, "rect_or_square", asset, refine))

    def test_photometric_match_keeps_background(self):
        from fi_strict_quota import light_match

        original = np.full((50, 50, 3), 90, np.uint8)
        alpha = np.zeros((50, 50, 1), np.float32)
        alpha[10:40, 10:40] = 1
        result = light_match(
            original,
            original,
            np.full_like(original, 150, dtype=np.float32),
            alpha,
            alpha,
            lambda z: z,
            (10, 10, 30, 30),
        )
        self.assertTrue(np.array_equal(result[:10], original[:10]))
        self.assertLess(abs(result[20, 20, 0].item() - 90), 3)

    def test_competing_scans_do_not_resurrect_square(self):
        import tempfile
        import json
        from pathlib import Path
        from fi_strict_quota import align_slots

        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for layer, shape in [
                ("night", "square"),
                ("night2", "square"),
                ("night3", "circle"),
            ]:
                p = Path(folder) / ("slots_" + layer) / "annotations" / "test.json"
                p.parent.mkdir(parents=True)
                objs = [
                    {
                        "shape": shape,
                        "class": "prohibition",
                        "bbox": [1716.9, 461.1, 1759.3, 505.0],
                    },
                    {
                        "shape": "square",
                        "class": "warning",
                        "bbox": [1717, 510, 1760, 553],
                    },
                ]
                p.write_text(
                    json.dumps(
                        {
                            "objects": objs,
                            "image": str(Path(folder) / "1785290331.808.jpg"),
                        }
                    )
                )
                paths.append(p)
            for order in [paths, paths[::-1]]:
                rec = align_slots(order)
                for row in rec.values():
                    self.assertEqual(
                        [o["shape"] for o in row["objects"]], ["circle", "square"]
                    )

    def test_manifest_covers_production_scan_generations(self):
        import json
        from pathlib import Path

        spec = json.loads(
            (
                Path(__file__).resolve().parents[1] / "config/fi_strict_20x50.json"
            ).read_text()
        )
        roots = spec["base_library"]["roots"]
        self.assertTrue(
            {"day3", "night3", "overseas3", "night4", "simfi"}.issubset(roots)
        )
        self.assertEqual(len(roots), len(set(roots)))
        self.assertEqual(len({i["class"] for i in spec["classes"]}), 20)
        self.assertTrue(all(c["quota"] == 50 for c in spec["classes"]))
        stop = next(c for c in spec["classes"] if c["class"] == "prohibition_stop_v4")
        self.assertEqual(stop["shape_family"], "octagon")

    def test_square_with_inner_circle(self):
        img = np.full_like(self.img, 120)
        cv2.rectangle(img, (24, 24), (76, 76), (0, 190, 240), -1)
        cv2.circle(img, (50, 50), 21, (15, 20, 170), 4)
        board = np.full((51, 51, 4), 1, np.float32)
        board[:, :, :3] = (0, 170, 230)
        cv2.circle(board, (25, 25), 18, (15, 20, 150, 1), 3)
        self.assertIsNotNone(fit(img, self.box, "rect_or_square", board, True))
        img[:] = 120
        cv2.circle(img, (50, 50), 25, (0, 190, 240), -1)
        cv2.circle(img, (50, 50), 22, (15, 20, 170), 4)
        self.assertIsNone(fit(img, self.box, "rect_or_square", board, True))

    def test_xml_uses_all_vertices_and_refuses_ambiguity(self):
        from fi_xml_review import resolve, bounds
        import xml.etree.ElementTree as ET

        triangle = ET.Element(
            "Object",
            edgePts00X="50",
            edgePts00Y="0",
            edgePts01X="100",
            edgePts01Y="80",
            edgePts02X="0",
            edgePts02Y="80",
        )
        self.assertEqual(bounds(triangle), [0, 0, 100, 80])
        self.assertIs(resolve([0, 0, 100, 80], [triangle]), triangle)
        self.assertIsNone(resolve([0, 90, 100, 170], [triangle]))
        with self.assertRaises(ValueError):
            resolve([0, 0, 100, 80], [triangle, triangle])

    def test_panel_recovery_preserves_raw_box(self):
        from fi_strict_quota import recover_panel

        img = np.full_like(self.img, 120)
        cv2.rectangle(img, (20, 20), (80, 80), (0, 190, 240), -1)
        cv2.circle(img, (50, 50), 19, (0, 0, 185), 3)
        obj = {"bbox": self.box, "shape": "square", "class": "speed_limit"}
        fixed = recover_panel(img, obj)
        self.assertEqual(fixed["detector_bbox"], self.box)
        self.assertEqual(fixed["bbox"], [20, 20, 81, 81])
        self.assertEqual(obj["bbox"], self.box)
