import unittest
import sys
from pathlib import Path
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc11_repeats import evaluate


class RepeatedMeasures(unittest.TestCase):
    def test_seed_resampling_stays_paired(self):
        # Each region contains two independent, equally large recording groups.
        data = np.tile([2,1,2,2,1,2],(4,2,5,1)).astype(float)
        data[:,0,3:,:] = [3,1,1,3,1,1]
        data[:,1,3:,:] = [1,1,3,1,1,3]
        keys = [(str(i),'RO' if i<2 else 'SK',.89,1,4) for i in range(4)]
        result = evaluate(data,keys,{},500,np.random.default_rng(42))
        for cc in ['RO','SK','micro','macro']:
            item = result[cc]['effects']['simulation']['box_r']
            self.assertAlmostEqual(item['pp'],0.)
            self.assertEqual((item['wins'],item['losses']),(1,1))
            self.assertAlmostEqual(item['min_pp'],-25.)
            self.assertAlmostEqual(item['max_pp'],25.)
            self.assertAlmostEqual(item['lo'],-25.)
            self.assertAlmostEqual(item['hi'],25.)
            self.assertAlmostEqual(result[cc]['effects']['hard']['box_p']['pp'],0.)

    def test_single_group_no_pseudo_precision(self):
        data = np.tile([0,0,1,0,0,1],(4,3,5,1)).astype(float)
        grouped = {str(i):'same' for i in range(4)}
        keys = [(str(i),'CZ',.9,1,1) for i in range(4)]
        output = evaluate(data,keys,grouped,500,np.random.default_rng(10))['CZ']
        self.assertEqual(output['units'],1)
        self.assertIsNone(output['absolute']['M']['box_p'])
        self.assertNotIn('lo',output['effects']['simulation']['box_r'])

    def test_reject_one_fit(self):
        with self.assertRaises(ValueError):
            evaluate(np.empty((2,1,5,6)),[1,2],{},500,np.random.default_rng(42))


if __name__=='__main__':
    unittest.main()
