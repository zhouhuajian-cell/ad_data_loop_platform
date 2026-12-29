import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc11_appearance_score import check_pair, PATCHES, WEIGHTS_SHA


class AppearanceScores(unittest.TestCase):
    def test_exact_correspondence(self):
        original = dict(seed=20261229,order='1',parent=WEIGHTS_SHA,arm='C',inputs='x',
                        hyper={'size':1536},augment='a',loss='b')
        alternate = dict(original,arm='E',patches=PATCHES,weak_control=True,restored_per_pass=419)
        check_pair(alternate,original)
        check_pair(dict(alternate,arm='F'),dict(original,arm='D'))
        for k,v in [('arm','F'),('seed',20261230),('order','2'),('weak_control',False),
                    ('restored_per_pass',418),('loss','v2'),('patches','x')]:
            with self.assertRaises(ValueError):
                check_pair(dict(alternate,**{k:v}),original)


if __name__=='__main__':
    unittest.main()
