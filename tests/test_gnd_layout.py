import sys, json, tempfile, unittest
from pathlib import Path
import cv2, numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from gnd_layout import build, project, annotate, TYPES, validate
from gnd_layout_qc import audit, supervision


def path(t):
    return np.array([t, 0.0, 0.0]), np.array([1.0, 0.0, 0.0])


K = np.array([[400.0, 0.0, 320], [0.0, 400.0, 180], [0.0, 0.0, 1.0]])
T = np.array(
    [
        [0.0, 0.0, 1.0, 0.0],
        [-1.0, 0.0, 0.0, 0.0],
        [0.0, -1.0, 0.0, 1.6],
        [0.0, 0.0, 0.0, 1.0],
    ]
)


class LayoutTest(unittest.TestCase):
    def test_release_requires_coverage_and_both_metrics(self):
        from benchmark_lane_heads import release_metrics

        r = release_metrics(
            dict(crosswalk=(85, 15, 15), transition=(85, 0, 16), stop=(85, 16, 0))
        )
        self.assertTrue(r["crosswalk"]["passed"])
        for key in [
            "stop",
            "transition",
            "tricolor",
            "topology_edges",
            "large_angle_fork",
        ]:
            self.assertFalse(r[key]["passed"])
        self.assertIsNone(r["tricolor"]["recall"])

    def test_overlay_does_not_bridge_occlusion(self):
        from gnd_layout import overlay

        line = dict(
            id=1,
            uv=[[x, 10] for x in range(12)],
            visible_samples=[0, 1, 2, 8, 9, 10, 11],
        )
        result = overlay(
            dict(
                lines=[line],
                nodes=[dict(visible=False, uv=[5, 10])],
                width=100,
                height=50,
            )
        )
        self.assertEqual(len(result["lines"]), 2)
        self.assertEqual(result["lines"][1]["points"][0], [8, 10])
        self.assertFalse(result["nodes"])

    def test_boundary_is_not_slowdown_paint(self):
        from lane_multitask import LABELS

        g = build(dict(kind="longitudinal"), path, 100)
        ids = np.zeros((360, 640), np.uint16)
        ids[200:300, 100:120] = 1
        ids[200:300, 320:340] = 2
        target, _ = supervision(g, dict(nodes=[]), ids)
        self.assertTrue(target[LABELS.index("white_solid"), :, 22].any())
        self.assertFalse(target[LABELS.index("longitudinal"), :, 22].any())
        self.assertTrue(target[LABELS.index("longitudinal"), :, 66].any())

    def test_parameters(self):
        for s in [
            dict(kind="bad"),
            dict(kind="fork", angle=float("nan")),
            dict(kind="tricolor", bands=["blue"] * 3),
            dict(kind="fork", gap=0),
        ]:
            with self.assertRaises(ValueError):
                validate(s)

    def test_topology(self):
        for k, inc, out in [("fork", 1, 2), ("merge", 2, 1), ("transition", 1, 1)]:
            for side in ["left", "right"]:
                g = build(dict(kind=k, side=side), path, 100)
                n = g["nodes"][0]
                self.assertEqual((len(n["incoming"]), len(n["outgoing"])), (inc, out))
                for i in n["incoming"]:
                    self.assertEqual(g["lines"][i - 1]["successors"], n["outgoing"])
                if k == "fork":
                    branch = g["lines"][-1]
                    self.assertEqual(branch["xyz"][-1][1] > n["xyz"][1], side == "left")

    def test_projection_and_occlusion(self):
        with tempfile.TemporaryDirectory() as temp:
            for k in TYPES:
                graph = build(dict(kind=k), path, 100)
                _, alpha, ids, info = project(graph, (360, 640), K, T, np.eye(4))
                self.assertEqual(ids.max(), len(graph["lines"]))
                self.assertTrue(alpha.any())
                protected = np.zeros_like(alpha, bool)
                protected[:, 320:] = True
                with self.assertRaises(ValueError):
                    annotate(graph, info, ids, alpha, alpha > 0, temp, "bad")
                alpha[protected] = 0
                sem = annotate(graph, info, ids, alpha, protected, temp, k)
                self.assertFalse(sem[protected].any())
                self.assertTrue(np.array_equal(sem > 0, ids > 0))
                y, weight = supervision(graph, info, ids)
                self.assertFalse(weight[y == 0].any())

    def test_temporal_integrity(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            g = build(dict(kind="fork"), path, 100)
            g["camera"] = dict(K=K.tolist(), Tcb=T.tolist())
            for sub in ["annotations", "synthetic_masks", "semantic_masks"]:
                (root / sub).mkdir()
            poses = []
            for i in range(2):
                pose = np.eye(4)
                pose[0, 3] = i
                poses.append(pose.tolist())
                rgb, a, ids, info = project(g, (360, 640), K, T, pose)
                sem = annotate(g, info, ids, a, np.zeros_like(a, bool), temp, str(i))
                cv2.imwrite(str(root / f"{i}_gnd.jpg"), rgb)
                for sub, v in [("semantic_masks", sem), ("synthetic_masks", a)]:
                    cv2.imwrite(str(root / sub / f"{i}.png"), v)
                (root / "annotations" / f"{i}.json").write_text(
                    json.dumps(
                        dict(
                            index=i,
                            frame=str(i),
                            layout=info,
                            synthetic_pixels=int(np.count_nonzero(a)),
                        )
                    )
                )
            (root / "layout.json").write_text(json.dumps(g))
            tr = root / "ego_trajectory.json"
            tr.write_text(json.dumps(dict(poses=poses, frame_timestamps=[0, 1])))
            self.assertTrue(audit(root)["geometry_checks_passed"])
            tr.write_text(json.dumps(dict(poses=poses[::-1], frame_timestamps=[0, 1])))
            with self.assertRaisesRegex(ValueError, "projection"):
                audit(root)
