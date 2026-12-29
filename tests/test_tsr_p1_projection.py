"""Synthetic P1 checks. Run with python -B -m unittest discover -s tests -p test_tsr_p1_projection.py."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import cv2
import numpy as np

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "tools")] + sys.path):
    import tsr_p1_project as projection
    import tsr_p1_screen as screen
    import tsr_p1_batch as batch
    from tsr_p0_engine import Engine
    from tsr_shape_guard import protect_neighbors


def scene(shape="square", angled=False, direction="up"):
    image = np.full((192, 256, 3), 110, np.uint8)
    art = np.zeros((81, 81, 4), np.uint8)
    if shape == "square":
        points = [[0, 0], [80, 0], [80, 80], [0, 80]]
        template = points
        if angled:
            points = [[3, 0], [80, 4], [77, 80], [0, 77]]
    elif shape == "triangle":
        template = [[40, 0], [0, 80], [80, 80]]
        points = [[45, 0], [0, 76], [80, 80]] if angled else template
        if direction == "down":
            points = [[x, 80-y] for x, y in points]
            template = [[x, 80-y] for x, y in template]
    else:
        template = cv2.ellipse2Poly((40, 40), (40, 40), 0, 0, 360, 5)
        points = cv2.ellipse2Poly((40, 40), (40, 36), 30, 0, 360, 5) if angled else template
    points = np.int32(points) + [108, 48]
    x, y, w, h = cv2.boundingRect(np.int32(points))
    cv2.fillConvexPoly(image, np.int32(points), (205, 70, 20) if shape == "square" else (15, 15, 220))
    cv2.circle(image, (148, 88), 15, (230, 230, 230), -1)
    cv2.fillConvexPoly(art, np.int32(template), (245, 245, 245, 255))
    art[27:54, 29:52, :3] = 10
    target = dict(shape=shape, box=[x, y, x+w, y+h], target_id="a", score=.99)
    geom = dict(shape=shape, confidence=.98, points=points.tolist())
    return image, target, geom, art


class ProjectionTests(unittest.TestCase):
    def test_views_and_frame_coordinates(self):
        for shape, direction in (("square", None), ("circle", None),
                                 ("triangle", "up"), ("triangle", "down")):
            for angled in (False, True):
                with self.subTest(shape=shape, direction=direction, angled=angled):
                    args = scene(shape, angled, direction)
                    src, target, geom, art = args
                    before = src.copy()
                    out, info = projection.project(*args, direction=direction)
                    self.assertTrue(info["ok"], info)
                    np.testing.assert_array_equal(src, before)
                    self.assertGreaterEqual(info["coverage"], .95)
                    self.assertGreaterEqual(info["mask_iou"], .72)
                    x, y, r, b = info["blend_bbox"]
                    np.testing.assert_array_equal(np.array(info["face_hull"]) + [x, y], geom["points"])
                    np.testing.assert_allclose(info["bbox"], target["box"], atol=5)
                    changed = np.any(out != before, axis=2)
                    self.assertTrue(changed[88, 148])
                    changed[y:b, x:r] = False
                    self.assertFalse(changed.any())

    def test_rejections(self):
        src, t, g, art = scene()
        tri = scene("triangle")
        flat = np.full_like(src, 100)
        folded = dict(g, points=[[108, 48], [188, 48], [140, 80], [108, 128]])
        for reason, args in [
                ("perspective_unstable", (src, t, folded, art)),
                ("low_contrast", (flat, t, g, art)),
                ("triangle_orientation_mismatch", tri + ("down",)),
                ("invalid_geometry", (src, t, dict(g, shape="circle"), art)),
                ("no_alpha", (src, t, g, art[:, :, :3])),
                ("invalid_alpha", (src, t, g, np.zeros_like(art))),
                ("outline_coverage", (src, t, g, scene("triangle")[3])),
                ("clipped", (src[:, :190], t, g, art))]:
            with self.subTest(reason=reason):
                before = args[0].copy()
                out, info = projection.project(*args)
                self.assertEqual(info, dict(ok=False, reason=reason))
                np.testing.assert_array_equal(out, before)

    def test_screen_red_faces(self):
        for shape in ("circle", "triangle"):
            for angled in (False, True):
                with self.subTest(shape=shape, angled=angled):
                    src, target, _, _ = scene(shape, angled)
                    self.assertEqual(screen.classify(src, target)["label"], shape)

    def test_excessive_perspective(self):
        for shape, points in [
                ("square", [[0, 0], [80, 0], [60, 80], [20, 80]]),
                ("triangle", [[5, 0], [0, 80], [80, 80]]),
                ("circle", cv2.ellipse2Poly((40, 40), (40, 25), 25, 0, 360, 5))]:
            with self.subTest(shape=shape):
                self.assertIsNone(projection.polygon(points, shape))

    def test_blue_board_with_triangle_glyph(self):
        src, t, _, _ = scene("square", True)
        cv2.fillConvexPoly(src, np.int32([[148, 58], [118, 116], [178, 116]]), (255,)*3)
        result = screen.classify(src, dict(t, shape="triangle"))
        self.assertEqual(result["label"], "square")
        self.assertEqual(result["geometry"]["evidence"]["source"], "blue_rim")
        np.testing.assert_array_equal(result["geometry"]["box"], t["box"])
        self.assertIsNone(screen.blue_panel(np.full_like(src, 100), t["box"]))
        self.assertIsNone(screen.classify(src, dict(box=[108, 48, 131, 71])))

    @patch.object(cv2, "setRNGSeed")
    @patch.object(np.random, "seed")
    def test_neighbors(self, *_):
        src, t, g, art = scene()

        def render(image, box, asset, shape, neighbors):
            return projection.project(image, t, g, asset)

        engine = Engine(None, None, None, None, render, protect_neighbors, None)
        engine.assets["s"] = art
        material = {"sha256": "s", "material": "fake", "class": "test", "semantic_verified": True}
        out, obj = engine.apply(src, t, [[190, 48, 222, 129]], material)
        self.assertIsNotNone(out, obj)
        np.testing.assert_array_equal(src[48:129, 190:222], out[48:129, 190:222])
        self.assertEqual(obj["source_bbox"], t["box"])
        self.assertEqual(obj["bbox"], projection.project(src, t, g, art)[1]["bbox"])
        out, reason = engine.apply(src, t, [[175, 48, 222, 129]], material)
        self.assertIsNone(out)
        self.assertEqual(reason, "neighbor_or_empty")

    def test_retry_and_restore(self):
        src, t, g, art = scene()
        engine = Mock()
        native = engine.render
        frame = dict(targets=[t], frame_id="f")
        selection = dict(reserved=False, targets={"a": dict(track=dict(rank=1, quality=1))})
        geometry = {"a": dict(label="square", geometry=g)}
        variants = []

        def attempt(image, frame, plan, folder):
            out, info = engine.render(image, t["box"], art, "square", neighbors=[])
            self.assertTrue(info["ok"])
            variants.append(out)
            return dict(passed=False, rendered=True, reason="pixel_check_failed", route="hold")

        engine.attempt.side_effect = attempt
        args = (engine, frame, selection, None, geometry, {}, {}, {}, set(), None)
        with patch.object(batch, "checked_image", return_value=src), patch.object(
                batch, "rank", return_value=[dict(direction=None)] * 7):
            record = batch.execute(*args)
            self.assertEqual(record["status"], "failed")
            self.assertEqual([a["mode"] for a in record["attempts"]], ["refit", "relight"] * 6)
            self.assertFalse(np.array_equal(*variants[:2]))
            self.assertIs(engine.render, native)
            engine.attempt.side_effect = RuntimeError("test abort")
            with self.assertRaisesRegex(RuntimeError, "test abort"):
                batch.execute(*args)
            self.assertIs(engine.render, native)

class FoldTest(unittest.TestCase):
    def test_fold(self):
        src,target,geom,art=scene()
        geom["points"][1:3]=geom["points"][2:0:-1]
        _,info=projection.project(src,target,geom,art)
        self.assertFalse(info["ok"])
        self.assertEqual(info["reason"],"nonconvex_outline")
