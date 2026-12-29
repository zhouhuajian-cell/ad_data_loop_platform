import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc13_eval import measure,decide,combine,assess
from rc13_views import windows


class TestRC13(unittest.TestCase):
    def setUp(self):
        self.row=({'sha':'a','labels':{'front':[[0,0,48,48]],'ignore':[]},'country':'DE'},
                  .9,[dict(box=[0,0,46,46],score=.95)],[],[])

    def test_boundaries(self):
        t,_,ds,_,_=self.row
        v=dict(measure(t,ds))
        self.assertEqual(v['medium']['tp_pred'],1)
        self.assertEqual(v['near']['tp_gt'],1)
        self.assertEqual(v['combined']['pred'],1)

    def test_routing(self):
        self.assertEqual(decide(self.row,'MLF',None),decide(self.row,'M',None))

    def test_duplicates(self):
        self.assertEqual(len(combine([],[],[[0,0,35,35,.9,1],[0,0,35,35,.8,4]],'MF')),1)
        t,_,ds,_,_=self.row
        self.assertEqual(dict(measure(t,ds*2))['combined']['tp_pred'],1)

    def test_windows(self):
        rects=list(windows(1920,1080))
        self.assertEqual(len(rects),6)
        for x in range(0,1920,10):
            for y in range(0,1080,10):
                self.assertTrue(any(l<=x<r and t<=y<b for l,t,r,b in rects))

    def test_far(self):
        row=({'country':'AT'},.9,[dict(box=[0,0,23,23],score=.95,source=dict(
            scores={'tile':.95},detection=.95,face_score=.95,box=[0,0,23,23]))],[],[])
        self.assertEqual(decide(row,'MF',{}),row[2])

    def test_empty(self):
        t=dict(country='AT',sha='b',labels=dict(front=[],ignore=[]))
        v=assess([(t,.92,[],[],[])],{},('M',))['AT/M/combined']
        self.assertIsNone(v['p'])
        self.assertIsNone(v['r'])
