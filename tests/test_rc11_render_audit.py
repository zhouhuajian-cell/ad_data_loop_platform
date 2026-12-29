import sys
from pathlib import Path
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc11_render_audit import compare, interior


class RenderSignals(unittest.TestCase):
    def test_same_opaque_panel(self):
        a = np.empty((128,128,3),dtype=np.uint8)
        a[:] = [160,72,21]
        a[35:89,40:88] = [210,210,210]
        result = compare(a,a,[0,0,128,128],'square')
        self.assertFalse(result['flags'])
        self.assertEqual(result['shifts'],{'white':0.,'blue':0.})
        self.assertEqual(result['blue_white'][0],result['blue_white'][1])

    def test_whitening(self):
        a = np.empty((128,128,3),dtype=np.uint8)
        a[:] = [155,70,30]
        a[40:86,40:86] = [207,207,207]
        b = a.copy()
        b[40:86,40:86] = [248,248,248]
        r = compare(a,b,[0,0,128,128],'square')
        self.assertEqual(set(r['flags']),{'white_up','bright_area','blue_contrast'})
        self.assertEqual(r['shifts']['white'],41.)
        self.assertEqual(r['blue_white'][1]-r['blue_white'][0],41.)

    def test_missing_palette_not_a_failure(self):
        a = np.full((48,48,3),190,np.uint8)
        b = np.zeros_like(a)
        s = compare(a,b,[0,0,48,48],'square')
        self.assertEqual(s['common'],{})
        self.assertFalse(s['flags'])
        self.assertIsNone(s['blue_white'])

    def test_crop_and_region(self):
        x = interior(124,118,'square')
        self.assertEqual(x.sum(),112*106)
        self.assertTrue(interior(22,22,'circle').sum()>interior(22,22,'triangle').sum())
        a = np.zeros((24,24,3),np.uint8)
        with self.assertRaises(ValueError):
            compare(a,a,[-1,0,11,11],'circle')
        with self.assertRaises(ValueError):
            compare(a,a,[2,2,18,18],'invalid')


if __name__=='__main__':
    unittest.main()
