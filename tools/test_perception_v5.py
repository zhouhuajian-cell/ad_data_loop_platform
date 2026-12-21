import unittest
import numpy as np
from perception_pipeline import resolve_overlaps, representatives, valid_detection
from delivery_readback import verify_pair
from tsr_engine import confirmed_speed


class V5(unittest.TestCase):
    def setUp(self):
        self.sign=dict(label="speed",score=.8,box=[.1,.1,.15,.15],frame=0)

    def test_invalid(self):
        for d in ({},dict(self.sign,score=float("nan")),dict(self.sign,box=[0,0,1,2]),dict(self.sign,visual_rejection=True)):
            self.assertFalse(valid_detection(d))

    def test_conflict(self):
        rows=resolve_overlaps([self.sign,self.sign,dict(self.sign,label="other",score=.78)],lambda a,b:1,True)
        self.assertEqual(len(rows),1)
        self.assertTrue(rows[0]["ambiguous"])

    def test_track(self):
        self.assertFalse(representatives([[self.sign]*3]))
        rows=representatives([[self.sign,dict(self.sign,frame=1,score=.9),dict(self.sign,frame=3,box=[.1,.1,.3,.35])]])
        self.assertEqual([r["frame"] for r in rows],[1,3])

    def test_speed(self):
        for cls,score,ok in [(0,.5,True),(4,.8,False),(0,.49,False)]:
            self.assertEqual(confirmed_speed(dict(pixel_check=dict(passed=True),model_check=dict(class_id=cls,iou=.7,confidence=score))),ok)

    def test_selected_sequence(self):
        import json,tempfile
        from pathlib import Path
        from tools.render_obj_task import bound_frames
        with tempfile.TemporaryDirectory() as tmp:
            available=[(str(Path(tmp)/(str(n)+".jpg")),None) for n in range(5)]
            data={"files":[{"path":available[n][0]} for n in (3,2)]}
            (Path(tmp)/"source_files.json").write_text(json.dumps(data))
            self.assertEqual(bound_frames(available,tmp,2),available[2:4])
            with self.assertRaises(ValueError):bound_frames(available[:3],tmp,2)

    def test_source_sign(self):
        from tsr_engine import compatible_speed_source
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"a.jpg"
            obj=dict(source_bbox=[10,10,40,40])
            xml='<root><LabelInfo><TrafficSign Amount="1"><Object shape="CIRCLE" LimitType="SPEED" type="MAXSPEED" isCovered="Level0" edgePts00X="10" edgePts00Y="10" edgePts01X="40" edgePts01Y="40"/></TrafficSign></LabelInfo></root>'
            p.with_suffix(".xml").write_text(xml)
            self.assertTrue(compatible_speed_source(p,[obj]))
            self.assertFalse(compatible_speed_source(p,[obj,obj]))
            p.with_suffix(".xml").write_text(xml.replace("Level0","Level1"))
            self.assertFalse(compatible_speed_source(p,[obj]))

    def test_readback(self):
        raw=np.zeros((100,100,3),np.uint8)
        region=np.zeros(raw.shape[:2],bool)
        region[25:40,25:40]=True
        sim=raw.copy()
        with self.assertRaises(ValueError):verify_pair(raw,sim,region)
        sim[region]=220
        self.assertEqual(verify_pair(raw,sim,region)["changed_pixels"],225)
        sim[-20:]=100
        for lossless in (False,True):
            with self.assertRaises(ValueError):verify_pair(raw,sim,region,lossless)
