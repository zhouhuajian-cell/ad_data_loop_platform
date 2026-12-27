"""Fleet test boundaries, blinded marks, coverage and false alarms."""
import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
if not sys.platform.startswith("linux"):
    raise unittest.SkipTest("requires the same Linux image pipeline as training")

import numpy as np
from tsr_native_sample import EU
from tsr_fleet_sample import protect, vehicle, region, day_of, folder, capture
from tsr_fleet_dedup import ordered, signature, cohort, validate
from tsr_fleet_blind import focus, parse, refine, objects
from tsr_fleet_score import strata, measures, clustered
from tsr_native_replay import assess


class FleetTests(unittest.TestCase):
    def test_named_sources(self):
        self.assertEqual(len({vehicle(cc) for cc in ("BR","RU","TH","ID","FR","AT")}),5)
        self.assertEqual(region("FR"),EU/"FR")
        self.assertEqual(vehicle("IT"),vehicle("RO"))
        self.assertRaises(ValueError,vehicle,"unknown")

    def test_capture_and_date(self):
        self.assertEqual(capture("/a/M57-2M_1.vin"),capture("/b/M57_2M_1/10.jpg"))
        self.assertEqual(day_of(3421.),"")
        self.assertEqual(folder("/a/20260909/b/2M/a.jpg"),"20260909")

    def test_historical_day_and_open_inputs(self):
        t=1793230000.
        stamp=day_of(t)
        src=str(EU/"IT"/stamp/"VIN_2M/M57-2M_234/1.jpg")
        r=dict(role="test",country="IT",vehicle=vehicle("IT"),day=stamp,folder=stamp,
               sha="a",pixel="b",packet="c",time=t,key=capture(src),source=src,
               gap=1.e12,gt_day=False,prior_day=False)
        validate([r],[])
        for change in (dict(role="train"),dict(day=""),dict(vehicle=vehicle("BR")),
                       dict(source=src.replace("VIN_2M","VIN_8M")),dict(country="RU")):
            with self.assertRaises(ValueError):
                validate([dict(r,**change)],[])
        self.assertRaises(ValueError,validate,[r,r],[])
        # Different folders for one vehicle can contain copies of a cross-border trip.
        older=dict(cc="FR",sha="old",time=t-33,role="train",source=str(EU/"FR"/stamp/"VIN_2M/ab.vin"))
        with self.assertRaises(ValueError):
            validate([dict(r,gap=33,prior_day=True)],[older])
        with self.assertRaises(ValueError):
            validate([dict(r,gap=444,prior_day=True)],[dict(older,time=t-444)])

    def test_isolate_invalid_historical_times(self):
        _,_,_,_,_,_,bad=protect([dict(cc="RU",time=345,role="prior_gt",sha="x")])
        self.assertEqual(bad["RU"],1)

    def test_deterministic_balance(self):
        data=[dict(day=str(i%3),sha=str(i)) for i in range(40)]
        seq=list(ordered(data))
        self.assertEqual(seq,list(ordered(data[::-1])))
        self.assertEqual(len(set(s["day"] for s in seq[:3])),3)
        self.assertEqual(len(seq),len(data))
        self.assertEqual(cohort(dict(gt_day=True,prior_day=False)),"gt_day_separate_capture")

    def test_repeats(self):
        z=np.random.default_rng(7).integers(0,220,(4,27,60),dtype=np.uint8)
        z[2]=z[0]+10
        z[3]=0
        v=signature(z)
        self.assertTrue(np.isfinite(v).all())
        self.assertTrue(v[0]@v[2]>.999)
        self.assertTrue(v[1]@v[2]<.5)

    def test_blank_does_not_mean_excluded(self):
        self.assertEqual(parse(3,"-"),[])
        self.assertEqual(parse(3,"?")[0]["box"],[0,0,1920,1080])
        self.assertRaises(ValueError,objects,{"1":"-"},[dict(),dict()])
        self.assertRaises(ValueError,parse,0,"610 75 42 4")
        self.assertRaises(ValueError,parse,0,"0 0 0 3")

    def test_geometry(self):
        r=parse(4,"311 45 12 14,a0 0 7 7,b8 244 8 22,i90 90 9 10")
        self.assertEqual([z["kind"] for z in r],["front","ad","rear","ignore"])
        self.assertEqual(r[0]["box"],[933,135,969,177])
        self.assertEqual(refine(dict(view=[10,30,240],frame=0),"f20 30 40 80")[0]["box"],[50,90,90,190])
        self.assertRaises(ValueError,refine,dict(view=[10,30,240],frame=0),"f20 30 130 120")
        for old in ([0,0,15,50],[1900,980,1920,1080]):
            x,y,s=focus(old)
            self.assertTrue(0<=x<=old[0]<old[2]<=x+s<=1920)
            self.assertTrue(0<=y<=old[1]<old[3]<=y+s<=1080)

    def test_no_box_credit_for_wrong_panel(self):
        a=[10,10,30,43]
        b=[50,70,65,95]
        g=dict(front=[a],ad=[b],ignore=[],rear=[])
        row=dict(labels=g,vehicle="x",country="BR",day="day1",a=assess(g,[dict(box=b,score=.99)]))
        m=measures([row],"a")
        self.assertEqual((m["frame"]["tp"],m["localized"]["tp"],m["ad_fp"]),(1,0,1))
        self.assertIsNone(m["empty_fpr"])
        self.assertIsNone(clustered([row],"a"))
        self.assertEqual(m["size_16"]["missed"],1)

    def test_groups_and_unknowns(self):
        r=dict(vehicle=vehicle("RO"),brightness=44,cohort="fresh_date",day="123")
        self.assertIn("scope/RO",strata(dict(r,country="RO")))
        self.assertIn("scope/transfer7",strata(dict(r,country="FR")))
        g=dict(front=[],ignore=[[0,0,90,100]],ad=[],rear=[])
        m=assess(g,[dict(box=[12,14,25,23],score=.80)])
        self.assertEqual(m["ignored"],1)
        self.assertFalse(m["boxes"])

    def test_empty_background_rate(self):
        g=dict(front=[],ignore=[],ad=[],rear=[])
        neg=dict(vehicle="A",day="1",labels=g,p=assess(g,[]))
        fp=dict(neg,p=assess(g,[dict(box=[1,1,16,22],score=.8)]))
        m=measures([neg,fp],"p")
        self.assertEqual(m["empty_fpr"],.5)
        self.assertIsNone(m["frame"]["r"])
        self.assertEqual(m["iou50"]["fp"],1)


if __name__=="__main__":
    unittest.main()
