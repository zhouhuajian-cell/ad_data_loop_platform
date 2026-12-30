"""Synthetic unit tests for the training-only triangle overlay."""
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr32_fix import is_2m, triangle


def attrs(points):
    return {f"edgePts0{i}{key}":str(v) for i,p in enumerate(points) for key,v in zip("XY",p)}


class FixTests(unittest.TestCase):
    def test_full_extent_preserves_left_corner(self):
        source=[[50.5,20.5],[73,60],[23,63]]
        box,points,orientation=triangle(attrs(source),120,100)
        self.assertEqual((box,points,orientation),([23,20.5,73,63],source,"up"))

    def test_order_and_inverted(self):
        _,points,direction=triangle(attrs([[70,20],[48,66],[23,20]]),100,100)
        self.assertEqual(direction,"down")
        self.assertEqual(points,[[48,66],[23,20],[70,20]])

    def test_unusable(self):
        for bad in ([-1,4], [15,12], [float("nan"),4], [10,101]):
            with self.assertRaises(ValueError):
                triangle(attrs([[5,2],[10,7],bad]),100,100)
        with self.assertRaises(KeyError):
            triangle(attrs([[5,2],[10,7]]),100,100)

    def test_dedicated_camera_only(self):
        self.assertTrue(is_2m("AT/123_2M_AT.JPG"))
        self.assertTrue(is_2m("CZ/2m/image.jpg"))
        for path in ("AT/12M/x.jpg","AT/8M/clip_2M_AT.jpg","AT/unknown.jpg"):
            self.assertFalse(is_2m(path))


if __name__=="__main__":
    unittest.main()
