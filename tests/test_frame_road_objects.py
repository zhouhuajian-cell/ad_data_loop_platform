from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frame_road_objects as road


class RoadEvidence(unittest.TestCase):
    def test_crash_barrel_needs_both_views_and_keeps_other_classes(self):
        model = SimpleNamespace(cfg={"labels": [road.BARREL, "锥桶"]})
        cone = dict(label="锥桶", box=[10, 10, 30, 40])
        drum = dict(label=road.BARREL, box=[50, 10, 80, 65])
        barrel = dict(label=road.BARREL, box=[90, 10, 120, 65])
        hits = [[cone, drum, barrel]]
        evidence = [(road.BARREL, drum["box"], [.19, .18], [.04, -.03]),
                    (road.BARREL, barrel["box"], [.19, .18], [.04, .02])]
        with patch.object(road, "evaluate", return_value=evidence):
            road.refine(model, [object()], hits)
        self.assertEqual(hits, [[cone, barrel]])

    def test_warning_sign_alone_is_insufficient(self):
        model = SimpleNamespace(cfg={"labels": [road.BUMP]})
        evidence = [(road.BUMP, (0, 0, 100, 60), [.18, .19], [.03, .04])]
        hits = [[dict(label=road.BUMP)]]
        with patch.object(road, "evaluate", return_value=evidence), patch.object(
                road, "transverse", return_value=2):
            road.refine(model, [object()], hits)
        self.assertEqual(hits, [[]])
