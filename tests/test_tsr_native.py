import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
from tsr_native_replay import assess,summarize,audit


class TestNative(unittest.TestCase):
    def test_duplicate_and_ignored(self):
        labels=dict(front=[[1,2,20,21]],ad=[[105,105,145,145]],rear=[],ignore=[[60,60,80,80]])
        raw=[dict(box=b,score=.7) for b in [[1,2,20,21],[1,2,19,20],[59,59,80,80],[100,100,130,130]]]
        result=assess(labels,raw)
        self.assertEqual((result["matched"],result["ignored"],result["ad"],len(result["fp"])),(1,1,1,2))

    def test_location_matters(self):
        labels=dict(front=[[1,2,20,21]],ad=[],rear=[],ignore=[])
        result=assess(labels,[dict(box=[100,100,130,130],score=.7)])
        score=summarize([dict(labels=labels,trial=result)],"trial")
        self.assertEqual(score["frame"]["tp"],1)
        self.assertEqual(score["localized"]["tp"],0)
        self.assertEqual(score["localized"]["fp"],1)
        self.assertEqual(score["iou50"]["fn"],1)

    def test_holdout(self):
        with self.assertRaisesRegex(ValueError,"country split"):
            audit([({"country":"RO"},"train",None)])


if __name__=="__main__":
    unittest.main()
