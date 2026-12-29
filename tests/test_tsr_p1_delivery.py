"""Hermetic P1 policy boundaries for the post-render stages."""
from pathlib import Path
import sys
import unittest
import numpy as np
import cv2

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_p1_symbol import identify,features,family
from tsr_p1_symbol_retry import confirmed
from tsr_p1_catalog_guard import accepted, FORMS
from tsr_p1_release import attribution,GEO
from tsr_p1_balance import pool_limits


class Delivery(unittest.TestCase):
    def test_advisory(self):
        x=dict(expected="a",prediction=dict(label="a",score=.54,margin=.025))
        self.assertTrue(confirmed(x))
        for key,value in (("label","other"),("score",.539),("margin",.024)):
            y=dict(x,prediction=dict(x["prediction"],**{key:value}))
            self.assertFalse(confirmed(y))

    def test_reject_artwork_substitution(self):
        item=dict(shape="triangle",material="warning_crossroad.png",
                  material_sha256=FORMS["warning_crossroad.png"])
        self.assertTrue(accepted(item))
        self.assertFalse(accepted(dict(item,material_sha256="0"*64)))
        self.assertFalse(accepted(dict(item,material="warning_narrow.png")))
        self.assertEqual(family("warning_steep_v2.png"),"warning_steep")

    def test_match(self):
        a=np.full((60,60,3),180,np.uint8)
        cv2.rectangle(a,(18,12),(31,47),(0,0,0),-1)
        b=cv2.rotate(a,cv2.ROTATE_90_CLOCKWISE)
        prototypes=np.array([features(a)]*28+[features(b)]*28)
        bank={"square":(["vertical"]*28+["horizontal"]*28,prototypes)}
        self.assertEqual(identify(bank,"square",a)["label"],"vertical")
        self.assertEqual(identify(bank,"square",b)["label"],"horizontal")

    def test_attribution(self):
        data={"old":{"x":{"reason":GEO,"frame":{"targets":[{"target_id":"t","usable":True}]}}},
              "winners":{"x":{"objects":[{"target_id":"other"}]}}}
        self.assertIn("其他",attribution(data,"x"))
        data["winners"]["x"]["objects"][0]["target_id"]="t"
        self.assertIn("原目标",attribution(data,"x"))

    def test_budget(self):
        pools={"square":[{"material":"x"}]}
        self.assertEqual(pool_limits(pools,{"x":3}),{"x":3})
        self.assertRaises(ValueError,pool_limits,pools,{"x":False})
        self.assertRaises(ValueError,pool_limits,pools,{"x":51})
        self.assertRaises(ValueError,pool_limits,pools,{"other":4})
