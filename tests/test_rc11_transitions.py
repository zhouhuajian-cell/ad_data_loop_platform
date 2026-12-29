from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc11_transitions import changes, localize


class DecisionBoundary(unittest.TestCase):
    def compare(self,gt,left,right,threshold=.89):
        label = dict(front=gt,ignore=[])
        sides = [localize(label,[dict(score=s,box=b) for s,b in x],threshold) for x in (left,right)]
        return changes(*sides,label)

    def test_near_score(self):
        g = [10,10,30,30]
        e, = self.compare([g],[(.888,g)],[(.891,g)])
        self.assertEqual((e['delta'],e['image_event'],e['reason']),(1,1,'score'))
        self.assertTrue(e['near_score'] and e['same_box'])

    def test_iou_drop(self):
        g = [0,0,40,50]
        e, = self.compare([g],[(.94,[0,0,20,50])],[(.95,[0,0,19,50])])
        self.assertEqual((e['delta'],e['image_event'],e['reason']),(-1,-1,'iou'))
        self.assertTrue(e['near_iou'])

    def test_image_credited_only_once(self):
        a,b = [20,20,50,50],[90,90,120,120]
        out = self.compare([a,b],[],[(.92,a),(.95,b)])
        self.assertEqual([r['image_event'] for r in out],[0,1])
        self.assertTrue(all(r['reason']=='absence' for r in out))
        self.assertEqual(sum(r['image_event'] for r in self.compare([a,b],[(.91,a)],[(.93,b)])),0)


if __name__=='__main__':
    unittest.main()
