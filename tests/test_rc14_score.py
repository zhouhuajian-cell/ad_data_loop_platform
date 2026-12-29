from pathlib import Path
import sys,unittest
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc14_score import count,empty,classify,bands


class JointTests(unittest.TestCase):
    def test_separate_size(self):
        b=[1,1,47,47]
        table=empty()
        self.assertEqual(count([([0,0,48,48],'Ban_Stop',None)],[],
              [dict(box=b,score=.81)],{tuple(b):'Ban_Stop'},table,Counter()),{0})
        self.assertEqual(table['medium']['Ban_Stop']['tp_pred'],1)
        self.assertEqual(table['near']['Ban_Stop']['tp_gt'],1)
        self.assertEqual(table['medium']['Ban_Stop']['gt'],0)
        self.assertEqual(bands([0,0,23,45]),('all',))

    def test_warning_consensus(self):
        boxes=[[i,0,i+33,33] for i in [0,60,120]]
        scores=dict(zip(map(tuple,boxes),[[0,1,1,0,0],[0,1,0,0,0],[1,0,1,1,1]]))
        ds,p=classify('W',[],[],[[b,.7,2] for b in boxes],scores,['Other','Warning_Child'])
        self.assertEqual([d['box'] for d in ds],boxes[:1])
        self.assertEqual(p[(0,0,33,33)],'Warning_Child')

    def test_extra_can_never_steal_true_positive(self):
        a,b=[0,0,30,30],[2,2,31,31]
        gt=[(a,'Warning_Child',None)]
        tab=empty()
        count(gt,[],[dict(box=b,score=.002),dict(box=a,score=.25)],
              {tuple(a):'Warning_Child',tuple(b):'Other'},tab,Counter())
        self.assertEqual(tab['combined']['Warning_Child']['tp_gt'],1)
        self.assertEqual(tab['combined']['Other']['tp_pred'],0)

    def test_other_wrong_and_ignore(self):
        a,b=[0,0,30,30],[50,20,90,55]
        tab=empty()
        count([(a,'Ban_Stop',None)],[b],[dict(box=q,score=.5) for q in (a,b)],
              {tuple(a):'Other',tuple(b):'Ban_Stop'},tab,Counter())
        self.assertEqual(tab['combined']['Ban_Stop']['located'],1)
        self.assertEqual(tab['combined']['Ban_Stop']['pred'],0)
        self.assertEqual(tab['combined']['Ban_Stop']['tp_gt'],0)

    def test_disagreement_is_not_released(self):
        b=[0,0,40,40]
        codes=['Other','Warning_Child','Ban_Stop']
        def route(i,j,gate):
            scores={tuple(b):[i,i,0,i,i,j,j,j,gate]}
            return classify('P',[],[[b,.9]],[],scores,codes)[1][tuple(b)]
        self.assertEqual(route(2,1,0),'Other')
        self.assertEqual(route(2,1,90),'Warning_Child')
        self.assertEqual(route(1,1,0),'Warning_Child')
        self.assertEqual(route(2,0,95),'Ban_Stop')
