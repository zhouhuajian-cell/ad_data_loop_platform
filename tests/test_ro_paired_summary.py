import unittest
from tools.ro_paired_summary import paired


class PairTest(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(index=i,sha=str(i//2),shape="circle",box=[i,0,30,30],primary=True)
                     for i in range(3)]
        self.plans = [dict(r, attempts=[dict(asset=a,stage="pixel") for a in "ab"], best=1)
                      for r in self.rows]
        self.trials = [dict(r,attempt=j,asset=a,best=j==1,status="passed",pixel=True,
                            rc10m=j==(r["index"]>0),joint=j==(r["index"]>0))
                       for r in self.rows for j,a in enumerate("ab")]

    def test_fallback_is_frame_union(self):
        out = paired(self.rows,self.plans,self.trials[::-1])["all"]
        self.assertEqual(out["fallback"],(3,2))
        self.assertEqual((out["new_frames"],out["lost_frames"]),(1,0))

    def test_reject_partial_or_duplicate(self):
        for trials in (self.trials[:-1], self.trials+self.trials[:1]):
            with self.assertRaises(ValueError):
                paired(self.rows,self.plans,trials)

    def test_reject_mismatched_joint(self):
        self.trials[0]["status"]="unchecked"
        with self.assertRaises(ValueError):
            paired(self.rows,self.plans,self.trials)
