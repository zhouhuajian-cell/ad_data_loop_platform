"""Synthetic, read-only validations of filtering, clock boundaries and image identity."""
import io
import random
import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))

from rc15_road import clip_group,distance,expected
from rc15_road_draw import pick,verify_path
from rc15_road_extra import distinct,fingerprint
from rc15_road_audit import windows


def sample(t,margin,group='a',cc='AT',seen=False):
    return dict(country=cc,group=group,time=t,margin_s=margin,known_recording=seen)


class RoadTests(unittest.TestCase):
    def test_clip_id_does_not_change_across_seconds(self):
        name='M57_2M_LYNKk01-001_0729_3_20260730_064001_'
        self.assertEqual(clip_group(name+'110'),clip_group(name.lower()+'111'))
        self.assertEqual(expected(name+'111')-expected(name+'110'),60)
        self.assertIsNone(expected(name.replace('_2M_', '_8M_')+'110'))
        self.assertEqual(distance([0,220],120),100)

    def test_legacy_and_guards(self):
        a=pick([sample(0,120),sample(12,121),sample(132,200),sample(134,141),sample(400,160,seen=True)],
               9,'AT',random.Random(42))
        self.assertEqual([x['time'] for x in a],[12,134])

    def test_czech_is_diagnostic(self):
        a=[sample(t,m,k,'CZ',True) for t,m,k in
           [(4,75,'a'),(7,124,'b'),(130,123,'a'),(240,118,'a'),(400,60,'b')]]
        b=pick(a,8,'CZ',random.Random(1))
        self.assertEqual([x['time'] for x in b],[7,130])
        self.assertTrue(all(x['known_recording'] for x in b))

    def test_small_group_sampling(self):
        rows=[sample(121*i,150,'a') for i in range(20)]+[sample(121*25,130,'b')]
        a=pick(rows,5,'AT',random.Random(15))
        self.assertEqual(len(a),5)
        self.assertEqual({r['group'] for r in a},{'a','b'})

    def test_overlap_and_dhash(self):
        self.assertFalse(distinct(1,[0]))
        self.assertFalse(distinct((1<<12)-1,[0]))
        self.assertTrue(distinct((1<<13)-1,[0]))
        bounds=windows([dict(path='clip_004',start=1000,group='a'),dict(path='clip_009',start=1300,group='a')])
        self.assertEqual(bounds['a'],(760,1360))
        with self.assertRaises(ValueError):verify_path(Path('untrusted.jpg'))

    def test_wrong_dimensions(self):
        from PIL import Image
        blob=io.BytesIO()
        Image.new('RGB',(256,144)).save(blob,format='JPEG')
        with self.assertRaisesRegex(ValueError,'unexpected format'):fingerprint(blob.getvalue())
