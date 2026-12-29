import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc12_distance import measure
from rc12_signnet_score import evaluate
from rc12_hub import pair


class RangeContract(unittest.TestCase):
    def test_cross_band_assignment(self):
        gt=dict(front=[[0,0,47,47],[80,80,104,104]],ignore=[])
        pred=[dict(box=[0,0,48,48],score=.99),dict(box=[80,80,104,104],score=.8)]
        z=dict(measure(gt,pred,.89))
        self.assertEqual(z[24,48]['found'],1)
        self.assertEqual(z[24,48]['predicted'],0)
        self.assertEqual(z[48,10000]['true_predictions'],1)
        self.assertEqual(z[24,10000]['gt'],2)
        self.assertEqual(pair(z[24,10000]),'100.00% / 50.00%')

    def test_one_sign_one_hit(self):
        gt=dict(front=[[2,3,100,100]],ignore=[])
        d=dict(box=gt['front'][0],score=.99)
        self.assertEqual(pair(dict(measure(gt,[d,d],.89))[24,10000]),'50.00% / 100.00%')

    def test_end_to_end_missed_and_unknown(self):
        source=dict(sha='one',country='RO',code='max_speed',number=80)
        r=evaluate([source,dict(source,code='Other')],['max_speed','max_speed'],[70,80],
                   ['max_speed','Other','Hard_recog'],[dict(source,sha='two')])['all']
        self.assertEqual([r[k] for k in ('tp','fp','fn','gt','number_ok','number_n')],[1,1,1,2,0,2])
        self.assertEqual(r['classes']['max_speed']['confusions']['missed'],1)


if __name__=='__main__':
    unittest.main()
