import copy
import json
import unittest
import numpy as np
from tools.render_selected import annotate_squares, square_counts


class ReviewIntegration(unittest.TestCase):
    def test_mixed_frame_and_full_frame_rescue(self):
        image = np.zeros((100,100,3),np.uint8)
        square = dict(scene_shape="square",bbox=[10,10,55,55],source_bbox=[10,10,55,55],
                      frame_qc="unchecked",rc10m_check={"matched":True})
        objects = [dict(scene_shape="circle"),square,copy.deepcopy(square)]
        records = [dict(status="unchecked",object_index=2,reason="no_matching_detection",
                        pixel_check=dict(passed=True)),
                   dict(status="passed",object_index=1,pixel_check=dict(passed=True),
                        model_check=None,full_frame_check=dict(iou=.75,confidence=.8,class_id=4))]
        counts = square_counts()
        before = copy.deepcopy(records)
        annotate_squares(image,image,objects,records,counts,lambda: None)
        self.assertEqual(records,before)
        self.assertNotIn("square_qc",objects[0])
        self.assertEqual(square["square_qc"]["decision"],"original_pass")
        self.assertEqual(square["frame_qc"],"unchecked")
        self.assertEqual(objects[2]["square_qc"]["location"],"unavailable")
        self.assertEqual((counts["total"],counts["original_pass"],counts["review_missing"]),(2,1,1))
        json.dumps(objects,allow_nan=False)

    def test_partial_record_never_promotes(self):
        image = np.zeros((100,100,3),np.uint8)
        obj = dict(scene_shape="square",bbox=[12,12,40,40],source_bbox=[12,12,40,40])
        counts = square_counts()
        annotate_squares(image,image,[obj],[],counts,lambda: None)
        self.assertEqual(counts["blocked"],1)
