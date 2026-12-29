from collections import Counter
import unittest

from tools.rc12_semantic_score import MISS, confusion, measures, report


class SemanticTests(unittest.TestCase):
    def test_score_order_and_unmatched(self):
        gt = [([0, 0, 12, 12], 'a'), ([50, 50, 80, 80], 'b')]
        hits = [dict(box=[0, 0, 12, 12], score=.5, fine_code='a'),
                dict(box=[0, 0, 6, 12], score=.9, fine_code='b')]
        m = confusion(gt, hits)
        self.assertEqual(m, Counter({('a', 'b'): 1, (MISS, 'a'): 1, ('b', MISS): 1}))
        self.assertEqual(measures(m, ['a'])['p'], 0)
        self.assertIsNone(measures(m, ['a'], True)['p'])
        self.assertIsNone(measures(m, ['b'], True)['r'])

    def test_other_and_no_samples(self):
        m = Counter({('Other', 'Other'): 3, ('Other', 'a'): 1, ('a', 'Other'): 2,
                     ('a', 'a'): 1, ('a', MISS): 1, (MISS, 'Other'): 1})
        self.assertEqual(measures(m, ['a']), dict(gt=4, predicted=2, tp=1, fp=1, fn=3, p=.5, r=.25))
        self.assertEqual(measures(m, ['a', 'Other'], True)['tp'], 4)
        self.assertIsNone(measures(m, ['missing'])['p'])
        self.assertIsNone(measures(m, ['missing'])['r'])

    def test_no_unapproved_extension(self):
        with self.assertRaisesRegex(ValueError, 'coverage'):
            report({}, {'classes': [{'code': str(i)} for i in range(36)]}, {})
