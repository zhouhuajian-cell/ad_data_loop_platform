import json
import math
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from rc15_weak_data import LABELS, context, edge
from rc15_weak import commit_label, Expert


class WeakClassTests(unittest.TestCase):
    def test_edge_expansion(self):
        im=np.zeros((100,100,3),dtype=np.uint8)
        im[31:35,40:60,0]=255
        view=context(im,[40,40,60,60])
        self.assertEqual(view.shape,(88,88,3))
        self.assertGreater(np.max(view[:35,:,0]),100)
        self.assertTrue(np.array_equal(context(im,[0,0,40,40]).shape,(88,88,3)))
        self.assertEqual(edge([5,15,30,32]),17)

    def test_raw_head(self):
        self.assertEqual(commit_label('max_speed','non_speed',.99,.99,.01)[0],'non_speed')
        self.assertEqual(commit_label('max_speed','non_speed',.91,.99,.01)[0],'max_speed')
        self.assertEqual(commit_label('max_speed','non_speed',.80,.72,.01)[0],'max_speed')
        self.assertEqual(commit_label('Other',LABELS[8],.96,.70,.01)[0],'Other')
        self.assertEqual(commit_label('Other',LABELS[8],.99,.70,.01)[0],LABELS[8])

    def test_speed_never_rewrites_nonconflicting_classes(self):
        for label in LABELS+['Warning_Child','Hard_recog']:
            if label!='max_speed':
                self.assertEqual(commit_label(label,LABELS[3],.999,.93,.001,'speed')[0],label)
        self.assertEqual(commit_label('max_speed',LABELS[5],.999,.85,.001,'speed')[0],'max_speed')

    def test_input_safety(self):
        for bad in (math.nan,math.inf,-1,1.1,True):
            with self.assertRaises(ValueError):
                commit_label('max_speed',LABELS[3],.999,bad,.001)
        with self.assertRaises(ValueError):
            commit_label('Other',LABELS[4],.95,.77,.03,'unknown')

    def test_known_weak_class_order(self):
        self.assertEqual(len(set(LABELS)),len(LABELS))
        self.assertEqual(LABELS[8],'E_SIGN_BICYCLE_STREET_END')
        self.assertEqual(LABELS[10],'E_SIGN_PEDESTRIAN_ZONE_END')
        manifest=Path(__file__).resolve().parents[1]/'configs/tsr/rc12_36.json'
        self.assertLessEqual(set(LABELS),{r['code']for r in json.loads(manifest.read_bytes())['classes']})
