import unittest
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from lane_paint import multicolor, classify, double_yellow
from lane_instances import pair_relation, instances
from PIL import Image


class TestLaneInstances(unittest.TestCase):
    def test_faded_bands_need_local_chroma(self):
        from lane_color_bands import tricolor

        rgb = np.full((540, 960, 3), 110, np.uint8)
        for i in range(100):
            width = 5 + i // 15
            for k, value in enumerate(
                [(139, 151, 164), (164, 155, 139), (139, 164, 151)]
            ):
                x = 400 + (k - 1) * 2 * width
                rgb[280 + i, x : x + width] = value
        self.assertEqual(next(tricolor(rgb))["bands"], ["blue", "yellow", "green"])
        rgb[:] = [139, 151, 164]
        self.assertFalse(list(tricolor(rgb)))

    def test_lane_heat_components(self):
        from benchmark_lane_heads import components

        heat = np.zeros((11, 36, 128), np.float32)
        heat[4, 10:12, 30:34] = 0.8
        heat[6, 12:14, 30:33] = 0.9
        heat[10, 15:17, 50:53] = 0.9
        self.assertEqual(
            [v[:5] for v in components(heat)], [[4, 30, 10, 4, 2], [10, 50, 15, 3, 2]]
        )

    def test_transition_alignment_and_heat(self):
        from lane_transitions import transition_edges, supported_points

        def stroke(y, length, x):
            return np.arange(y, y + length), np.full(length, x), np.full(length, 6)

        strokes = [
            ("solid", stroke(300, 70, 480)),
            ("dash_fragment", stroke(380, 12, 480)),
            ("dash_fragment", stroke(404, 12, 481)),
        ]
        edges = list(transition_edges(strokes))
        self.assertEqual([e["order"] for e in edges], ["dash_to_solid"])
        heat = np.zeros((11, 36, 128))
        self.assertFalse(list(supported_points(heat, edges)))
        heat[10, 19:22, 63:66] = 1
        self.assertEqual(len(list(supported_points(heat, edges))), 1)
        strokes[2] = ("dash_fragment", stroke(404, 12, 508))
        self.assertFalse(list(transition_edges(strokes)))

    def test_far_three_bands(self):
        from lane_color_bands import tricolor

        rgb = np.zeros((1080, 1920, 3), np.uint8)
        for i in range(65):
            w = 4 + i // 18
            for k, value in enumerate(np.eye(3, dtype=np.uint8) * 255):
                x = 1400 + (k - 1) * w
                rgb[451 + i, x : x + w] = value
        self.assertEqual(next(tricolor(rgb))["bands"], ["red", "green", "blue"])
        rgb[:, :, 1] = 0
        self.assertFalse(list(tricolor(rgb)))

    def test_glare_gap(self):
        rgb = np.full((540, 960, 3), 70, np.uint8)
        for y in range(30, 165):
            x = 480 - y
            w = 3 + y // 16
            rgb[270 + y, x : x + 3 * w] = [100, 108, 65]
            rgb[270 + y, x : x + w] = [195, 205, 150]
            rgb[270 + y, x + 2 * w : x + 3 * w] = [195, 205, 150]
        self.assertTrue(list(double_yellow(rgb)))

    def test_multitask_mirror(self):
        from lane_multitask import network, predict, LABELS

        image = np.zeros((128, 320, 3), np.uint8)
        image[70:110, 45:60] = [25, 150, 180]
        net = network().eval()
        scores = predict(net, [image, image[:, ::-1]])
        self.assertEqual(scores.shape, (2, len(LABELS), 36, 128))
        np.testing.assert_allclose(scores[0], scores[1, :, :, ::-1], atol=1e-5)

    def test_double_yellow_requires_perspective_and_gap(self):
        rgb = np.full((540, 960, 3), 60, np.uint8)
        for y in range(32, 174):
            x = 480 - y
            w = 3 + y // 16
            rgb[270 + y, x : x + w] = [220, 178, 36]
            rgb[270 + y, x + 2 * w : x + 3 * w] = [220, 178, 36]
        self.assertTrue(list(double_yellow(rgb)))
        self.assertFalse(list(double_yellow(np.roll(rgb, 400, axis=1))))
        for y in range(32, 174):
            x = 480 - y
            w = 3 + y // 16
            rgb[270 + y, x + w : x + 2 * w] = [220, 178, 36]
        self.assertFalse(list(double_yellow(rgb)))

    def test_three_ordered_bands(self):
        im = np.zeros((80, 80, 3), np.uint8)
        pts = np.column_stack([np.full(80, 40), np.arange(80)])
        widths = np.full(80, 24)
        im[:, 25:35, 0] = 255
        im[:, 35:45, 1] = 255
        im[:, 45:55, 2] = 255
        self.assertEqual(multicolor(im, pts, widths), ("red", "green", "blue"))
        im[:40] = im[:40, ::-1].copy()
        self.assertIsNone(multicolor(im, pts, widths))
        im[:, :, 2] = 0
        self.assertIsNone(multicolor(im, pts, widths))

    def test_no_paint(self):
        pts = np.column_stack([np.full(80, 40), np.arange(80)])
        self.assertEqual(
            classify(np.full((80, 80, 3), 110, np.uint8), pts, {}), "unknown"
        )

    def test_perspective(self):
        y = np.arange(90)
        width = 4 + y * 0.1
        a = y, 100 + y, width
        self.assertEqual(pair_relation(a, (y, 100 + y + width * 2, width)), "parallel")
        self.assertIsNone(pair_relation(a, (y, 100 + y + width * 2 + y * 0.65, width)))

    def test_graph_links(self):
        prob = np.zeros((5, 270, 960))
        prob[1, 20:210, 500:508] = 1
        prob[2, 85:98, 457:465] = 1
        prob[2, 117:135, 480:488] = 1
        image = Image.new("RGB", (960, 540))
        graph = instances(image, prob, {})
        links = [e for e in graph["relations"] if e["relation"] == "fork_candidate"]
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0]["side"], "left")
        self.assertEqual(graph["strokes"][links[0]["parent"]]["style"], "solid")
        self.assertEqual(len(set(links[0]["branch"])), 2)
        reverse = instances(image, prob[:, ::-1].copy(), {})
        self.assertEqual(
            [e["relation"] for e in reverse["relations"]], ["merge_candidate"]
        )
        prob[4, :, :] = 1
        self.assertFalse(instances(image, prob, {})["relations"])
