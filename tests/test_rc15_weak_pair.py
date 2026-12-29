import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc15_weak_pair import decide_pair
from rc15_weak_data import LABELS
from rc15_weak_audit import semantic


def probs(code,score):
    v=np.empty(len(LABELS))
    v.fill((1.-score)/(len(v)-1))
    v[code]=score
    return v


class PairTests(unittest.TestCase):
    def test_fallback(self):
        self.assertEqual(decide_pair('max_speed',.95,probs(3,.96),probs(1,.91),'paired_speed'),
                         ('max_speed','disagreement'))
        self.assertEqual(decide_pair('max_speed',.78,probs(3,.55),probs(3,.55),'paired_speed')[0],
                         'max_speed')

    def test_agreement(self):
        self.assertEqual(decide_pair('max_speed',.7,probs(3,.9),probs(3,.84),'paired_speed')[0],
                         LABELS[3])
        self.assertEqual(decide_pair('max_speed',.9,probs(3,.94),probs(2,.97),'paired_speed')[0],
                         'max_speed')
        self.assertEqual(decide_pair('Other',.82,probs(8,.96),probs(8,.98),'paired_speed')[0],'Other')

    def test_vectors(self):
        for bad in [np.zeros(len(LABELS)), np.full(len(LABELS),np.nan),np.array([.5,.5])]:
            with self.assertRaises(ValueError):
                decide_pair('max_speed',.3,bad,probs(2,.97),'paired_speed')

    def test_source_attributes(self):
        o=dict(firstAttribute='LIMIT',LimitType='SPEED',type='RELEASE',LimitTypeOverseas='TrafficReduce')
        self.assertEqual(semantic(dict(o,trafficReduceSubType='NonMotorizedArea')),LABELS[8])
        self.assertEqual(semantic(dict(o,trafficReduceSubType='PedestrianOrChild')),LABELS[10])
        self.assertEqual(semantic(dict(o,LimitTypeOverseas='CityLimit',type='UNKNOWN')),LABELS[5])
        self.assertEqual(semantic(dict(o,LimitTypeOverseas='Zone',type='MAXSPEED')),LABELS[3])
        self.assertEqual(semantic(dict(o,LimitTypeOverseas='Motorway',type='UNKNOWN')),LABELS[11])
