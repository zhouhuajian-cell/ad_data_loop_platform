"""Regression guards for passive suggestions only."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import tsr_ro_notice as notice


class PassiveTest(unittest.TestCase):
    def setUp(self):
        orig=np.zeros((192,228,3),dtype=np.uint8)
        orig[:]=[155,65,20]
        orig[60:130,62:115]=[200,200,200]
        self.raw=cv2.imencode('.jpg',orig)[1].tobytes()
        self.rendered=orig.copy()
        self.rendered[60:130,62:115]=[253,255,255]
        self.obj=dict(bbox=[35,30,160,155],source_bbox=[35,30,160,155],
                      orig_class='crosswalk',scene_shape='square',material='ro_road_sign_g66.png',
                      frame_qc='passed',rc10m_check={'matched':True},qc3_check={'route':'candidate'})

    def test_non_ro_or_disabled(self):
        with patch.object(notice,'active',return_value=False):
            for country in ('BR','AT','RO'):
                obj=deepcopy(self.obj)
                notice.after_checks(country,self.raw,self.rendered,[obj])
                self.assertEqual(obj,self.obj)

    def test_advice_does_not_replace_previous_checks(self):
        obj=deepcopy(self.obj)
        pixels=self.rendered.copy()
        with patch.object(notice,'active',return_value=True):
            notice.after_checks('RO',self.raw,self.rendered,[obj])
        warning=obj.pop('ro_notice')
        self.assertEqual(obj,self.obj)
        self.assertEqual(warning['advice'],'hold')
        self.assertFalse(warning['semantic_verified'])
        self.assertIn('crossing_loss_risk',warning['reasons'])
        self.assertIn('blue_white_overexposure',warning['reasons'])
        np.testing.assert_array_equal(pixels,self.rendered)

    def test_reverse_direction_is_informational(self):
        obj=dict(self.obj,orig_class='traffic sign',material='ro_road_sign_g01.png')
        image=cv2.imdecode(np.frombuffer(self.raw,np.uint8),cv2.IMREAD_COLOR)
        notice.annotate(self.raw,image,[obj])
        item=obj['ro_notice']
        self.assertEqual(item['context'],'crossing_source_unconfirmed')
        self.assertEqual(item['advice'],'no_signal')
        self.assertFalse(item['semantic_verified'])
        self.assertEqual(obj['frame_qc'],'passed')

    def test_guard_failure_fails_to_notice_only(self):
        obj=deepcopy(self.obj)
        with patch.object(notice,'active',side_effect=RuntimeError('offline')):
            notice.after_checks('RO',self.raw,self.rendered,[obj])
        warning=obj.pop('ro_notice')
        self.assertEqual(obj,self.obj)
        self.assertEqual(warning['advice'],'unavailable')
        self.assertFalse(warning['semantic_verified'])


if __name__=='__main__':
    unittest.main()
