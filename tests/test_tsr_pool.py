import hashlib
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_frame_pool import frames,filter_targets,eligible

class PoolTests(unittest.TestCase):
    def test_mixed(self):
        a=[5,10,30,40];b=[55,12,89,48]
        row=dict(path="/local/RO/a.jpg",sha256=hashlib.sha256(b"local").hexdigest(),
                 width=100,height=100,hits=[dict(label="max_speed",box=a),dict(label="Other",box=b)])
        entry=frames([row],set(),set())["RO"][0]
        self.assertEqual(entry["protected_boxes"],[a])
        self.assertEqual([x['box'] for x in entry['boxes']],[b])
        dets=[(dict(bbox=a),"circle"),(dict(bbox=b),"circle")]
        with patch.dict(sys.modules,source_frames=Mock(read_bytes=lambda _:b"local")):
            self.assertEqual(filter_targets({row['path']:entry},row['path'],dets),dets[1:])
        self.assertFalse(frames([row],{"different"},set()))
        self.assertFalse(frames([row],set(),{row['sha256']}))
    def test_face_and_review(self):
        self.assertEqual(eligible(dict(face_group="back",simulation_only=True),True),"back")
        self.assertEqual(eligible(dict(fine_code="Other"),False),"other")
        self.assertEqual(eligible(dict(label="OTHER"),False),"other")
        self.assertIsNone(eligible(dict(fine_code="Other",manual_label="Ban_NoEntry"),False))
        for g in ("junk","ad","artifact","back_suspect","unclear"):
            self.assertIsNone(eligible(dict(face_group=g,fine_code="Other"),False))
        self.assertIsNone(eligible(dict(label="待细分"),False))
        self.assertEqual(eligible(dict(fine_code="Ban_NoEntry",manual_label="Other"),False),"other")
