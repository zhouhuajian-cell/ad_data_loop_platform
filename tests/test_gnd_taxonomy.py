import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from gnd_layout import build
from gnd_taxonomy import capabilities, catalog, identity
from perception_gnd import boundary_groups, proposals


class MarkingContract(unittest.TestCase):
    def test_catalog_roundtrip(self):
        self.assertEqual(len(catalog()), 107)
        recipes = [r for r in catalog().values() if r["preset"]]
        self.assertEqual(len(recipes), 27)
        for row in recipes:
            graph = build(row["preset"], lambda t: (np.array([t,0.,0.]), np.array([1.,0.,0.])), 100)
            self.assertEqual(graph["definition"], identity(row["name"]))
        self.assertEqual(identity("斑马线"), identity("人行横道线"))
        self.assertIsNone(identity("分岔点"))
        self.assertNotEqual(identity("黄色左虚右实"), identity("左虚右实车道"))

    @patch.dict("os.environ", {}, clear=True)
    def test_review_only(self):
        self.assertFalse(any(r["enabled"] for r in capabilities()["items"]))

    def test_nearby_stripes_are_ordered(self):
        def stroke(x, start, end, style):
            return dict(color="white",width=5,style=style,points=[[x,y] for y in range(start,end,5)])
        left = [stroke(100,220,260,"dash_fragment"),stroke(100,280,330,"dash_fragment")]
        for x, expected in [(110,["dash_solid"]),(90,["solid_dash"]),(380,["solid","dash"])]:
            self.assertEqual([p for _,p in boundary_groups(left+[stroke(x,220,330,"solid")])],expected)

    def test_unknown_direction_cannot_produce_a_right_fork(self):
        graph = dict(strokes=[],relations=[dict(relation="fork_candidate",point_supported=True)])
        self.assertEqual(list(proposals(graph,np.zeros((11,36,128)),(540,960),{"右分叉"})),[])
