import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from score_lane_nodes import assignment
from score_lane_styles import counts
from validate_lane_joint import check
from perception_gnd import refine_stroke, directed_edges
from lane_structure import supported
from lane_color_bands import plausible_road_axis
from lane_consensus import temporal_candidates
from score_lane_candidates import channels
from benchmark_lane_heads import release_metrics


class JointChecks(unittest.TestCase):
    def test_never_infer_topology_direction_from_heatmap(self):
        def row(pkg, t, x=20):
            z = [8, x, 7, 4, 4, 0.85]
            return [f"/{pkg}/img_ori/{t}.jpg", [1080, 1920], [z], [z]]

        a, b, c = row("x", "1.0"), row("x", "1.1"), row("x", "1.2")
        hit = list(temporal_candidates(a, b, c))[0]
        self.assertEqual(hit["label"], "分叉点候选")
        self.assertNotIn("direction", hit)
        self.assertFalse(hit["validated"])
        for other in [row("z", "1.2"), row("x", "1.2", 40), row("x", "1.8")]:
            self.assertFalse(list(temporal_candidates(a, b, other)))
        b[2] = []
        self.assertFalse(list(temporal_candidates(a, b, c)))
        self.assertEqual(channels("黄色左虚右实"), {2, 3})
        self.assertEqual(channels("虚转实"), {10})
        self.assertEqual(channels("三色线"), set())

    def test_peripheral_color_bands(self):
        span = np.linspace(8, 16, 60)
        self.assertFalse(plausible_road_axis(np.linspace(35, 39, 60), span, 960))
        self.assertFalse(plausible_road_axis(np.linspace(925, 921, 60), span, 960))
        self.assertTrue(plausible_road_axis(np.linspace(300, 120, 60), span, 960))
        self.assertTrue(plausible_road_axis(np.full(60, 480), span, 960))

    def test_marking_direction(self):
        strokes = [
            dict(points=[[30, 20], [30, 40]]),
            dict(points=[[20, 15], [22, 18]]),
            dict(points=[[24, 21], [26, 25]]),
        ]
        edge = dict(
            point_supported=True,
            relation="fork_candidate",
            point=[30, 30],
            parent=0,
            branch=[1, 2],
        )
        self.assertEqual(directed_edges(edge, strokes)["outgoing"], [[0], [1, 2]])
        self.assertIsNone(
            directed_edges(dict(edge, relation="merge_candidate"), strokes)
        )
        self.assertIsNone(directed_edges(dict(edge, point_supported=False), strokes))
        change = dict(
            point_supported=True,
            relation="transition_candidate",
            order="solid_to_dash",
            solid=0,
            dashes=[1, 2],
        )
        self.assertEqual(directed_edges(change, strokes)["incoming"], [[0]])
        self.assertIsNone(directed_edges(dict(change, order="dash_to_solid"), strokes))

    def test_stop_and_longitudinal(self):
        rgb = np.zeros((540, 960, 3), dtype=np.uint8)
        rgb[350:355, 100:400] = 210
        self.assertTrue(supported(rgb, 5, [100, 337, 400, 360]))
        self.assertFalse(supported(rgb, 6, [100, 337, 400, 360]))
        rgb[350:, :, :] = 180
        self.assertFalse(supported(rgb, 5, [100, 337, 400, 360]))
        rgb[:] = 60
        for y in (310, 330, 350, 370):
            rgb[y : y + 8, 201:222] = 220
        self.assertTrue(supported(rgb, 6, [171, 303, 242, 387]))
        self.assertFalse(supported(rgb, 5, [171, 303, 242, 387]))

    def test_assignment(self):
        self.assertEqual(assignment([[1, 2]], [[1, 1], [0, 1]]).tolist(), [1, 1, 0])
        self.assertEqual(assignment([], []).tolist(), [0, 0, 0])
        self.assertEqual(assignment([[1, 2]], [[8, 1]]).tolist(), [0, 1, 1])
        self.assertEqual(
            assignment([[1, 2], [4, 2]], [[2, 2], [-2, 2]]).tolist(), [2, 0, 0]
        )

    def test_release(self):
        r = release_metrics(
            {"diverge": (85, 15, 15), "transition": (85, 16, 10), "gore": (0, 0, 7)}
        )
        self.assertTrue(r["diverge"]["passed"])
        self.assertFalse(r["transition"]["passed"])
        self.assertFalse(r["gore"]["passed"])
        self.assertIsNone(r["gore"]["precision"])
        self.assertEqual(r["gore"]["recall"], 0)
        self.assertFalse(r["left_merge"]["passed"])

    def test_dense(self):
        a = np.array([[False, True], [True, True]])
        b = np.array([[True, True], [True, False]])
        self.assertEqual(counts(a, b).tolist(), [2, 1, 1])

    def test_photometry(self):
        rgb = np.zeros((540, 960, 3), np.uint8)
        heat = np.zeros((4, 36, 128))
        heat[0] = 0.8
        s = dict(
            style="solid",
            width=5,
            color="unknown",
            points=[[120, y] for y in range(240, 340, 10)],
        )
        self.assertEqual(refine_stroke(s, heat, rgb)["color"], "unknown")
        rgb[:, 119:122] = 180
        self.assertEqual(refine_stroke(s, heat, rgb)["color"], "white")
        rgb[:, 119:122] = [210, 190, 50]
        self.assertEqual(refine_stroke(s, heat, rgb)["color"], "unknown")
        heat[0] = 0
        heat[2] = 0.9
        self.assertEqual(refine_stroke(s, heat, rgb)["color"], "yellow")
        rgb[:, 122:] = [210, 190, 50]
        self.assertEqual(refine_stroke(s, heat, rgb)["color"], "unknown")

    def test_seal(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "run"
            sha = p.with_suffix(".sha")
            p.write_bytes(b"row")
            sha.write_bytes(b"abc")
            p.with_suffix(".sealed").write_text(
                json.dumps(
                    dict(
                        frames=1,
                        digest=hashlib.sha256(p.read_bytes()).hexdigest(),
                        hashes=hashlib.sha256(sha.read_bytes()).hexdigest(),
                    )
                )
            )
            self.assertEqual(check(str(p))["frames"], 1)
            sha.write_bytes(b"xyz")
            with self.assertRaises(ValueError):
                check(str(p))
