import unittest
import numpy as np
from gnd_lane_delivery import merge, repaint, PALETTE


class LaneMerge(unittest.TestCase):
    def test_edit_precedence(self):
        original=np.array([[PALETTE[1],PALETTE[2],PALETTE[1]]])
        merged=merge(original,np.array([[0,0,2]],np.uint8),np.array([[0,1,1]],np.uint8))
        np.testing.assert_array_equal(merged,PALETTE[[[1,0,2]]])
        np.testing.assert_array_equal(original,PALETTE[[[1,2,1]]])

    def test_bad_label(self):
        mask=np.zeros((2,2),np.uint8)
        for gt in (None,np.zeros((3,3,3),np.uint8),np.ones((2,2,3),np.uint8)):
            with self.assertRaises(ValueError):
                merge(gt,mask,mask)

    def test_empty_scene(self):
        blank=np.zeros((64,64,3),np.uint8)
        with self.assertRaises(ValueError):
            repaint(blank,blank)


if __name__=='__main__':
    unittest.main()
