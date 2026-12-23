import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch as mock_patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from lane_fork_verifier import patch, features, fit
from score_fork_verifier import assign, read_sealed, node_targets, assign_points
from mine_fork_training import start_points
from fork_arms import evidence
from evaluate_fork_contacts import stabilize, unpatch
from audit_fork_routes import track


class ForkChecks(unittest.TestCase):
    def test_point_radius_direction_and_duplicates(self):
        truth = [("right", (40, 60), 1)]
        detections = [
            ("left", 40, 60, 0.9),
            ("right", 20, 35, 0.9),
            ("right", 40, 90, 0.8),
        ]
        self.assertEqual(assign_points(detections, truth), [(2, 0)])
        self.assertEqual(assign_points(detections[:2], truth), [])
        self.assertEqual(
            assign_points(detections + [("right", 40, 65, 0.8)], truth), [(3, 0)]
        )

    def test_double_parent_still_one_node(self):
        a = dict(point=[1, 2, 3], side="right", main_id=7, branch_id=8)
        nodes, conflicts = node_targets([a, dict(a, main_id=66)])
        self.assertEqual(len(nodes), 1)
        self.assertEqual(conflicts[0]["main_ids"], [7, 66])
        for b in (dict(a, side="left"), dict(a, branch_id=9)):
            with self.assertRaises(ValueError):
                node_targets([a, b])

    def test_route_coordinates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pose_imu").mkdir()
            file = root / "pose_imu" / "inter.txt"
            file.write_text("0 1 2 3\n1 4 5 6\n")
            points, crs = track(root)
            self.assertIsNone(crs)
            np.testing.assert_array_equal(points, [[1, 2], [4, 5]])
            (root / "pose_opt").mkdir()
            optimized = root / "pose_opt" / "result_EPSG32651.txt"
            optimized.write_text("0,10,20,3\n1,40,50,6\n")
            points, crs = track(root)
            self.assertEqual(crs, "32651")
            np.testing.assert_array_equal(points, [[10, 20], [40, 50]])

    def test_votes_must_be_in_destination_coordinates(self):
        with mock_patch(
            "evaluate_fork_contacts.transport", side_effect=lambda a, b, p: p + (b - a)
        ):
            self.assertEqual(
                stabilize([1, 2, 3], [9, 10, 11], [1, 2, 3]),
                [[9, 9, 9], [10, 10, 10], [11, 11, 11]],
            )
            self.assertEqual(stabilize([1, 2], [9, 10], [1, 6]), [[9], [10]])

    def test_unpatch(self):
        left = dict(box=[10, 20, 90, 60], direction="left")
        right = dict(left, direction="right")
        np.testing.assert_allclose(unpatch([31, 28], left), unpatch([64, 28], right))

    def test_mirror(self):
        im = np.arange(100 * 200, dtype=np.uint8).reshape(100, 200)
        a = patch(im, [30, 10, 130, 60], "left")
        b = patch(im[:, ::-1], [69, 10, 169, 60], "right")
        np.testing.assert_allclose(a, b, atol=1)
        with self.assertRaises(ValueError):
            patch(im, [20, 20, 20, 60], "left")

    def test_constant(self):
        im = np.full((100, 150), 77, np.uint8)
        z = features(im, dict(box=[2, 2, 122, 62], direction="right"))
        # The float32 Gaussian blur can leave sub-micro-unit residuals.
        for channel in z:
            np.testing.assert_allclose(channel, 0, atol=2e-6)
        _, signals, _ = evidence(im[:64, :96])
        self.assertEqual(signals[8], 0)
        with self.assertRaises(ValueError):
            fit([(z, 1, "only")], 2)

    def test_duplicate_frames_do_not_reweight_event(self):
        rng = np.random.default_rng(123)
        samples = [
            ([rng.random(5) for _ in range(3)], label, str(i))
            for i, label in enumerate([1, 1, -1, -1])
        ]
        np.testing.assert_allclose(
            fit(samples, 2), fit(samples + [samples[0]] * 20, 2), atol=1e-9
        )

    def test_one_to_one_contact(self):
        a = dict(direction="left", box=[10, 10, 100, 100])
        truth = [("left", (31, 30), 1)]
        self.assertEqual(len(assign([a, a], truth)), 1)
        self.assertFalse(assign([dict(a, direction="right")], truth))
        self.assertFalse(assign([a], [("left", (110, 80), 2)]))
        self.assertEqual(assign([], truth), [])
        self.assertEqual(assign([a], []), [])

    def test_seal(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "raw"
            raw = json.dumps(["p", "sha", [1920, 1080], []]).encode()
            p.write_bytes(raw)
            Path(str(p) + ".sealed").write_text(
                json.dumps(dict(frames=1, digest=hashlib.sha256(raw).hexdigest()))
            )
            self.assertEqual(len(read_sealed(str(p))), 1)
            p.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                read_sealed(str(p))

    def test_sort_closed_islands_by_motion(self):
        parts = [np.array([[x, 1, 0], [x + 1, 1, 0], [x, 1, 0]]) for x in [6, 3, 0]]
        first, ordered = next(start_points(parts, np.array([1, 0])))
        self.assertEqual(first[0], 0)
        self.assertEqual(ordered[-1][0, 0], 6)
