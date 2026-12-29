from collections import Counter
import unittest

from tools.rc12_head_infer import (MISS, RELEASE, choose, evaluate_class, summarize,
                                   verify_scores)


class CPUHeadTests(unittest.TestCase):
    def test_country_and_source(self):
        for cc in ['RO', 'SK']:
            with self.assertRaises(ValueError):
                choose(cc, [], {})
        frames = ['b'*64, 'a'*64]
        example = dict(country='CN', tsr_release=RELEASE, box=[10, 18, 44, 36])
        pred = {frames[0]: [], frames[1]: [dict(example, score=.8), dict(example, score=.9)]}
        self.assertEqual(choose('CN', frames, pred),
                         [dict(frame_id=frames[1], box=example['box'], score=.9)])
        with self.assertRaises(ValueError):
            choose('DE', frames, pred)

    def test_no_hard_recog_substitution(self):
        scores = dict(Other=.2, max_speed=.8, Hard_recog=None, Ban_Stop=None)
        labels = ['Other', 'max_speed']
        codes = set(labels) | {'Ban_Stop'}
        row = dict(fine_code='max_speed', fine_score=.8, scores=scores)
        verify_scores(row, labels, codes)
        for change in (dict(Hard_recog=0), dict(Ban_Stop=0), dict(max_speed=.7)):
            with self.assertRaises(ValueError):
                verify_scores(dict(row, scores={**scores, **change}), labels, codes)
        with self.assertRaises(ValueError):
            verify_scores(dict(row, fine_code='Other'), labels, codes)
        routes = {'CN': {'labels': labels}}
        result = evaluate_class(dict(code='Hard_recog', model_id=None), Counter(), ['CN'], routes)
        self.assertEqual(result['status'], 'unverified')
        self.assertIsNone(result['end_to_end'])

    def test_missing_head_differs_from_missing_truth(self):
        matrix = Counter({('Ban_Stop', MISS): 1})
        routes = {'AT': {'labels': ['Other']}}
        row = evaluate_class(dict(code='Ban_Stop'), matrix, ['AT'], routes)
        self.assertEqual(row['status'], 'unsupported')
        self.assertEqual(row['end_to_end']['fn'], 1)
        self.assertEqual(evaluate_class(dict(code='Other'), matrix, ['AT'], routes)['status'], 'no_gt')

    def test_unmatched_rows_and_changed_class(self):
        rows = [dict(country='AT', gt_code='a', fine_code='a', archive_code='Other'),
                dict(country='AT', gt_code=None, fine_code='a', archive_code='a')]
        missed = [dict(country='AT', gt_code='a')]
        summary = summarize(rows, missed, {'Other', 'a'})['pooled_8']
        self.assertEqual(summary['archive_agree'], 1)
        self.assertEqual(summary['fine_code']['end_to_end_targets'],
                         dict(gt=2, predicted=2, tp=1, fp=1, fn=1, p=.5, r=.5))
        self.assertEqual(summary['archive_code']['end_to_end_targets']['tp'], 0)
        self.assertEqual(summary['fine_code']['matched']['gt'], 1)
