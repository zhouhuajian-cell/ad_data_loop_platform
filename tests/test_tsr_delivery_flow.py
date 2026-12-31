from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import importlib.util
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))


@unittest.skipUnless(importlib.util.find_spec("cv2") and importlib.util.find_spec("torch"), "Linux inference environment")
class Flow(unittest.TestCase):
    def setUp(self):
        import tsr_delivery_flow
        self.flow=tsr_delivery_flow

    def test_input_fallback(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            for sub in ("CAM2M","CAM8M"):
                folder=base/sub
                folder.mkdir()
                for file in ("one.VIN","one.avi","two.jpg"):
                    (folder/file).touch()
            groups=list(self.flow.inputs(base))
            self.assertEqual([[p.name for p in g] for g in groups],[["one.VIN","one.avi"],["two.jpg"]])
            def decode(path,seconds):
                if path.suffix==".VIN":
                    raise ValueError("bad VIN")
                yield 4,"frame"
            skipped=[]
            with patch.object(self.flow,"frames",decode):
                self.assertEqual(list(self.flow.read_group(groups[0],1,skipped)),[(base/"CAM2M/one.avi",4,"frame")])
            self.assertEqual(len(skipped),1)
            with self.assertRaises(ValueError):
                list(self.flow.inputs(base/"CAM8M"))

    def test_no_double_read_after_valid_vin(self):
        with patch.object(self.flow,"frames",return_value=iter([(1,"decoded")])) as decode:
            self.assertEqual(list(self.flow.read_group(["a.vin","a.avi"],1,[])),[("a.vin",1,"decoded")])
            decode.assert_called_once()

    def test_screens_actual_encoded_crop(self):
        import cv2
        import numpy as np
        img=np.zeros((96,96,3),dtype=np.uint8)
        cv2.putText(img,"50",(18,60),cv2.FONT_HERSHEY_SIMPLEX,1.3,(255,255,255),3)
        encode=lambda im:cv2.imencode(".jpg",im)[1].tobytes()
        record={"box":[4,4,92,92]}
        result=self.flow.screen(img,encode(img),record)
        self.assertGreater(result["clarity"]["ratio"],.8)
        with self.assertRaisesRegex(ValueError,"loss of sign detail"):
            self.flow.screen(img,encode(cv2.GaussianBlur(img,(21,21),6)),record)
        with self.assertRaisesRegex(ValueError,"resolution"):
            self.flow.screen(img,encode(img),dict(box=[2,2,28,28]))

    def test_no_nested_output(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError,"separate input"):
                self.flow.produce(Path(tmp)/"out",tmp,Path("bad-manifest"),"BR",1,1,1)


if __name__=="__main__":
    unittest.main()
