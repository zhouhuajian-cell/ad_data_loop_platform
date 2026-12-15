import unittest

from tsr_semantics import resolve_visual_shape


class ShapeConflictTests(unittest.TestCase):
    def test_crosswalk_outer_square_overrides_circle(self):
        self.assertEqual(resolve_visual_shape('square', 'circle', 'crosswalk', .701),
                         ('square', 'measured_crosswalk'))

    def test_weak_or_other_classes_do_not_force_square(self):
        self.assertEqual(resolve_visual_shape('square', 'circle', 'crosswalk', .4), ('circle', 'vlm'))
        self.assertEqual(resolve_visual_shape('square', 'circle', 'mandatory', .9), ('circle', 'vlm'))
        self.assertEqual(resolve_visual_shape('unknown', 'circle', 'crosswalk', .9), ('circle', 'vlm'))


if __name__ == '__main__':
    unittest.main()
