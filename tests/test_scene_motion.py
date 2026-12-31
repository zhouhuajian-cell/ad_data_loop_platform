import sys
from pathlib import Path
import unittest
from unittest.mock import patch
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import scene_motion as m
import scene_language as l
import scene_review as review


def detection(i,category,x,width,y=0,forward=0):
    return dict(label=category,score=.96,frame=i,box=[x-width/2,.36,x+width/2,.62],
                world_xy=(forward,y),x_m=16,y_m=y,ego_yaw=0,obs_ts=i*.2,lidar_points=12)


def clip(*tracks):
    return dict(uid="test",source_hash="s",revision="r",group="g",
                frames=[dict(index=i,readable=True,source_sha256=str(i)) for i in range(15)],
                times=[i*.2 for i in range(15)],tracks=list(tracks),tags={},presets=[],context={})


def events(c,q):
    return l.language_events(c,l.plan_scene(q))


class PhysicalMotion(unittest.TestCase):
    def test_real_lateral_entry_and_common_motion(self):
        tr=[detection(i,"car",x,.13,y=3-.35*i,forward=2*i)
            for i,x in enumerate([.25,.29,.33,.37,.41,.45,.48,.49,.5])]
        c=clip(tr)
        e,=events(c,"前方车辆变道加塞")
        self.assertEqual(e["motion"]["method"],"ego_corridor_3d")
        self.assertFalse(e["training_eligible"])
        self.assertEqual(events(clip(tr,[dict(d,y_m=d["y_m"]+.1) for d in tr]),"加塞"),[])
        self.assertEqual(events(clip([dict(d,world_xy=(0,d["y_m"])) for d in tr]),"加塞"),[])

    def test_occlusion_and_preappearance(self):
        cars=[detection(i,"car",.22,.23,forward=i) for i in range(10)]
        ped=[detection(i+3,"person",.34+.025*i,.04,y=2.3-.45*i,forward=3) for i in range(5)]
        c=clip(cars,ped)
        e,=events(c,"行人从车后冲出")
        self.assertEqual(e["motion_context"],[1,2])
        self.assertEqual(e["trigger"][0],3)
        self.assertEqual(events(clip(cars[3:],ped),"鬼探头"),[])
        self.assertEqual(events(clip(cars,[dict(d,world_xy=(0,0)) for d in ped]),"鬼探头"),[])
        class Judge:
            identity="fixture"
            def vote(self,images,text,swap=False,**kw):
                return [.9,.05,.05] if swap else [.05,.9,.05]
        with patch.object(review,"marked_frame",return_value=Image.new("RGB",(10,10))):
            rv=review.review_event({"test":c},e,Judge(),"鬼探头")
        self.assertEqual(rv["review_frames"][:2],[1,2])
        self.assertEqual(rv["vote"],"reject")
        self.assertTrue(rv["motion"])

    def test_lights_and_deceleration(self):
        def car(a):
            return [detection(i,"car",.5,.10+.009*i,forward=14*i*.2+a*(i*.2)**2/2)
                    for i in range(11)]
        q="前车急刹亮刹车灯"
        with patch.object(m.flow,"brake_lamp_score",side_effect=lambda c,i,b:.035 if i>=3 else 0):
            result,=events(clip(car(-4)),q)
            self.assertAlmostEqual(result["motion"]["accel_mps2"],-4)
            self.assertEqual(events(clip(car(0)),q),[])
            self.assertEqual(events(clip(car(-1)),q),[])
        with patch.object(m.flow,"brake_lamp_score",return_value=.04):
            self.assertEqual(events(clip(car(-4)),q),[])

    def test_timing_and_light_spike(self):
        self.assertEqual(m.times({"times":[1.,1.],"frames":[{},{}]}),[])
        self.assertIsNone(m.onset([.0,.1,.0]))
        self.assertIsNone(m.onset([.1,.1,.1]))
        self.assertEqual(m.onset([.0,.1,.1]),1)

    def test_no_semantic_escape(self):
        for q in ("鬼探头","加塞","急刹亮灯","前方车辆变道加塞","有车切入"):
            self.assertEqual(events(clip(),q),[])
