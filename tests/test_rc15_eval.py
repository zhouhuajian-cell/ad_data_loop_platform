import sys, unittest
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc15_archive import polygon
from rc15_measure import update,summarize,pr,band
from rc15_real import distance
from rc15_fused import take


class Validation(unittest.TestCase):
    def test_geometry(self):
        ref={'shape':'SQUARE','edgePts00X':'1','edgePts00Y':'10',
             'edgePts01X':'9','edgePts01Y':'8','edgePts02X':'12','edgePts02Y':'17',
             'edgePts03X':'2','edgePts03Y':'19'}
        self.assertEqual(polygon(ref,(100,100)),([1,8,12,19],False))
        ref['edgePts00X']='-4'
        self.assertEqual(polygon(ref,(100,100)),([0,8,12,19],True))
        with self.assertRaises(ValueError):polygon(dict(ref,edgePts00Y='nan'),(100,100))

    def test_independent_edges(self):
        stats=defaultdict(lambda:defaultdict(Counter))
        t=dict(gt=[([1,1,49,49],'max_speed')],ignore=[])
        b=[0,0,46,46]
        update(t,[[b,.95]],{tuple(b):'max_speed'},stats,Counter())
        self.assertEqual(stats['medium']['max_speed']['tp_pred'],1)
        self.assertEqual(stats['near']['max_speed']['tp_gt'],1)
        self.assertEqual(stats['near']['max_speed']['tp_pred'],0)
        self.assertEqual(band([0,0,23,60]),('all',))

    def test_wrong_class(self):
        stats=defaultdict(lambda:defaultdict(Counter))
        b=[1,1,36,36]
        update(dict(gt=[(b,'max_speed')],ignore=[]),[[b,.88]],{tuple(b):'Other'},stats,Counter())
        full=summarize({'AT':stats})['all']['combined']
        self.assertEqual(pr(full['DETECT']),[100,100])
        self.assertEqual(pr(full['BUSINESS']),[None,0])
        self.assertEqual(full['BUSINESS']['located'],1)

    def test_false_positive_and_unknown(self):
        stats=defaultdict(lambda:defaultdict(Counter));record=Counter()
        a,b=[1,1,40,40],[51,51,90,90]
        update(dict(gt=[],ignore=[a]),[[a,.8],[b,.6]],{tuple(a):'Other',tuple(b):'Other'},stats,record)
        self.assertEqual(record['empty24_hit'],1)
        self.assertEqual(stats['combined']['DETECT']['pred'],1)

    def test_small_box_overlap(self):
        a,b,c=[0,0,22,22],[0,0,25,25],[40,40,92,92]
        row={'M':[[a,.91]],'scores':[{'large':.7},{'large':.64}],'pool':[[b,.9],[c,.8]]}
        self.assertEqual(take(row,'large',.64),[[a,.91],[c,.64]])
        self.assertEqual(take(row,'large',.65),[[a,.91]])

    def test_temporal_guard(self):
        self.assertEqual(distance(1785.,[1679,1850,2804]),65.)
        self.assertEqual(distance(1800.,[1800.]),0.)
