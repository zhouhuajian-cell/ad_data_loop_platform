from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from rc16_rare import BIKE, CITY, WALK, refine


def check(code, image, country='AT', box=(10, 20, 82, 50)):
    return refine({'country': country, 'boxes': [box]}, {}, None, [code], [image])[0]


def field(color):
    image = np.empty((64, 64, 3), dtype=np.uint8)
    image[:] = color
    return image


def framed(color):
    image = field(198)
    image[6:58, 6:58] = color
    image[9:55, 9:55] = 198
    return image


class RareTests(unittest.TestCase):
    def test_supplement_and_city(self):
        image = field(170)
        image[:10] = [178, 80, 31]
        image[22:42, 14:50:4] = 23
        self.assertEqual(check(CITY, image), 'Other')
        self.assertEqual(check(CITY, framed([180, 75, 40])), CITY)

    def test_neutral_compact_or_long_directional_panel(self):
        image = framed(38)
        for cc in ('AT', 'CZ'):
            self.assertEqual(check(CITY, image, cc, (11, 7, 71, 47)), CITY)
            self.assertEqual(check(CITY, image, cc, (11, 7, 171, 47)), 'Other')
        self.assertEqual(check(CITY, image, 'RU', (11, 7, 171, 47)), CITY)

    def test_diagonal_evidence(self):
        y, x = np.mgrid[:64, :64]
        for cc, code in [('AT', BIKE), ('CZ', WALK)]:
            plain = field([223, 107, 36])
            self.assertEqual(check(code, plain, cc), 'Other')
            plain[abs(x+y-63)<6] = [68, 61, 184]
            self.assertEqual(check(code, plain, cc), code)

    def test_low_light_and_different_styles(self):
        self.assertEqual(check(WALK, field([51, 19, 10]), 'CZ'), WALK)
        self.assertEqual(check(BIKE, field(120), 'DE'), BIKE)

    def test_no_change_to_unrelated_labels_or_small_boxes(self):
        row = {'country':'AT', 'boxes':[[0, 0, 23, 60],[5, 6, 80, 38],[2, 4, 80, 44]]}
        labels = [CITY,'Other','max_speed']
        crops = [field(112)]*3
        outputs = refine(row, {}, None, labels, crops)
        self.assertIsNot(outputs, labels)
        self.assertEqual(outputs, labels)

    def test_input_immutable_and_invalid_contract(self):
        im = field(120)
        lab = [BIKE]
        result = refine({'country':'AT','boxes':[[2, 1, 35, 30]]}, {}, None, lab, [im])
        self.assertEqual(lab, [BIKE])
        self.assertEqual(result, ['Other'])
        self.assertTrue((im == 120).all())
        with self.assertRaises(ValueError):
            check(CITY, im.astype(float))
        with self.assertRaises(ValueError):
            check(BIKE, im[:24])
        with self.assertRaises(ValueError):
            check(CITY, im, box=(0, 0, 0, 50))
        with self.assertRaises(ValueError):
            refine({'boxes':[]}, {}, None, [], [im])
