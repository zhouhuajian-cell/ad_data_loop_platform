import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import numpy as np
import rc11_effects as eff


class Effects(unittest.TestCase):
    def test_contrast_and_decomposition(self):
        values = np.array([[.40],[.42],[.46],[.50],[.58]])
        result = dict(zip(eff.SIGNS,eff.differences(values)[:,0]))
        self.assertAlmostEqual(result['D-M'],18)
        self.assertAlmostEqual(result['C-A'],8)
        self.assertAlmostEqual(result['D-B'],12)
        self.assertAlmostEqual(result['simulation'],10)
        self.assertAlmostEqual(result['hard'],6)
        self.assertAlmostEqual(result['interaction'],4)
        self.assertAlmostEqual(result['D-M'],result['A-M']+result['hard']+result['simulation'])

    def test_undefined_does_not_leak(self):
        values = np.array([[np.nan],[.42],[.46],[.50],[.58]])
        result = dict(zip(eff.SIGNS,eff.differences(values)[:,0]))
        self.assertTrue(np.isnan(result['D-M']))
        self.assertAlmostEqual(result['simulation'],10)

    def test_block_bootstrap_and_alignment(self):
        def row(sid,tp,fp=0):
            counts = dict(tp=tp,fp=fp,fn=1-tp)
            return dict(panel='native',sha=sid,country='RO',positive=1,empty=0,threshold=.89,
                        image=counts,box=counts)
        rows = {a:[row('a',1),row('b',0,1)] for a in 'MAB'}
        rows.update({a:[row('b',1),row('a',1)] for a in 'CD'})
        one = eff.process_panel(rows,{'a':'g','b':'g'},'native',500,np.random.default_rng(1))['RO']
        self.assertEqual(one['effects']['simulation']['image_r'],{'pp':50.})
        self.assertEqual(one['pairs']['B-D']['gained'],1)
        self.assertEqual(one['pairs']['A-C']['removed_fp'],1)
        two = eff.process_panel(rows,{'a':'g1','b':'g2'},'native',500,np.random.default_rng(2))['RO']
        self.assertEqual(two['effects']['simulation']['image_r']['lo'],0.)
        self.assertEqual(two['effects']['simulation']['image_r']['hi'],100.)
        rows['M'][0]['threshold'] = .35
        with self.assertRaisesRegex(ValueError,'alignment'):
            eff.process_panel(rows,{'a':'g1','b':'g2'},'native',500,np.random.default_rng(2))


if __name__=='__main__':
    unittest.main()
