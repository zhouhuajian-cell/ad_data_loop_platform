import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc11_first_contrast import comparison, render


class FirstContrast(unittest.TestCase):
    def sample(self,key,hit,wrong):
        metric = dict(tp=hit,fp=wrong,fn=1-hit)
        return dict(sha=key,positive=1,country='RO',threshold=.89,image=metric,box=metric)

    def test_same_frames_and_unit_weight(self):
        base = {'r':self.sample('r',1,0),'s':self.sample('s',0,1)}
        sim = {'s':self.sample('s',1,0),'r':self.sample('r',1,0)}
        data = {'A':base,'M':base,'C':sim}
        z = comparison(data,{'r':'g','s':'f'},reps=500)
        self.assertEqual(z['RO']['gained'],1)
        self.assertEqual(z['micro']['lost'],0)
        self.assertEqual(z['micro']['pr'][2],[1.]*4)
        self.assertEqual(z['RO']['ci'][1],[0.,100.])
        self.assertIn('+50.00',render(z,{'RO':'罗马尼亚','micro':'微平均'}))
        secondary = comparison(data,{'r':'g','s':'g'},reps=500)
        self.assertEqual(secondary['RO']['ci'][0],[None,None])
        with self.assertRaises(ValueError):
            comparison(data,{'r':'g'})
        sim['s']['threshold'] = .3
        with self.assertRaises(ValueError):
            comparison(data,{'r':'g','s':'f'})


if __name__=='__main__':
    unittest.main()
