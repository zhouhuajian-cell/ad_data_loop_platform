import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import rc11_train as train
from rc11_pair import apply_patch, bounds
from rc11_pair_select import selected, QC


class TestAppearance(unittest.TestCase):
    def test_crop_boundary(self):
        self.assertEqual(bounds([0,3,30,31],100,70),[0,0,48,48])
        self.assertEqual(bounds([85,51,97,69],100,70),[64,32,100,70])
        with self.assertRaises(ValueError):
            bounds([85,51,107,69],100,70)

    def test_only_supported_unambiguous_frames(self):
        obj = dict(target_id='x',bbox=[10,10,30,30],source_bbox=[10,10,31,31],shape='circle')
        match = dict(nearest_target='x',association='replacement_parent',score=.86,box=[10,11,32,30])
        r = dict(independent_detector=QC,training_eligible=False,labels_complete=False,
                 review_queue='other_candidates',original_independent=[match],synthetic=obj,
                 frame_id='frame',render_sha256='sha')
        self.assertEqual(selected(r)['source'],'frame')
        self.assertIsNone(selected(dict(r,review_queue='edit_contact')))
        self.assertIsNone(selected(dict(r,original_independent=[match,match])))
        self.assertIsNone(selected(dict(r,original_independent=[dict(match,score=.34)])))
        self.assertIsNone(selected(dict(r,original_independent=[dict(match,box=[1,1,11,11])])))
        with self.assertRaises(ValueError):
            selected(dict(r,training_eligible=True))

    def test_patch_guards(self):
        image = np.full((20,35,3),100,np.uint8)
        _,encoded = cv2.imencode('.png',np.full((5,10,3),207,np.uint8))
        apply_patch(image,encoded.tobytes(),[5,6,15,11])
        self.assertEqual(np.count_nonzero(image!=100),5*10*3)
        self.assertTrue(np.all(image[6:11,5:15]==207))
        for box in [[5,6,16,11],[-1,6,9,11],[30,10,40,15]]:
            with self.assertRaises(ValueError):
                apply_patch(image,encoded.tobytes(),box)

    def test_no_context_or_label_changes(self):
        with tempfile.TemporaryDirectory() as work, patch.object(train,'R',Path(work)):
            dest = Path(work)/'patches'
            dest.mkdir()
            _,original = cv2.imencode('.jpg',np.full((64,64,3),18,np.uint8))
            _,alternate = cv2.imencode('.png',np.full((20,20,3),141,np.uint8))
            binary = alternate.tobytes()
            (dest/'id.png').write_bytes(binary)
            control = dict(name='sim_id',digest=hashlib.sha256(binary).hexdigest(),region=[10,10,30,30])
            args = (original.tobytes(),[[.3,.3,.3,.3]],880,64)
            a,x = train.augment(*args)
            b,y = train.augment(*args,control=control)
            np.testing.assert_array_equal(x,y)
            changed = np.any(a!=b,axis=0)
            self.assertTrue(changed[10:30,10:30].all())
            self.assertEqual(int(changed.sum()),400)
            with self.assertRaises(ValueError):
                train.augment(*args,control=dict(control,digest='unknown'))


if __name__=='__main__':
    unittest.main()
