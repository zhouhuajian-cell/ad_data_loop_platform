import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.rc12_real_fp import review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.rows = []
        for folder in ('images/train', 'labels/train'):
            (self.root / folder).mkdir(parents=True)
        for key, score in [('a', .30), ('b', .90), ('c', .29)]:
            name = 'negative_' + key * 64
            self.rows.append(dict(name=name, conf=score, negative=True, country='BR'))
            if score >= .30:
                (self.root / 'images/train' / (name + '.jpg')).write_bytes(key.encode())
                (self.root / 'labels/train' / (name + '.txt')).write_bytes(b'')
        self.raw = json.dumps(self.rows).encode()

    def build(self, ranks, data=b'ba'):
        return review(self.raw, self.root, {'vehicle': ranks}, sha256(self.raw).hexdigest(),
                      sha256(data).hexdigest())

    def test_only_explicit_approvals(self):
        report = self.build([1])
        self.assertEqual(report['names'], [self.rows[0]['name']])
        self.assertEqual((report['triggered'], report['reviewed'], report['excluded']), (3, 2, 1))
        self.assertEqual(report['categories'], {'vehicle': 1})

    def test_reject_invalid_review(self):
        for ranks in ([], [-1], [2], [True], [0, 0]):
            with self.assertRaisesRegex(ValueError, 'review'):
                self.build(ranks)

    def test_reject_crop_drift_and_nonempty_labels(self):
        with self.assertRaisesRegex(ValueError, 'crops changed'):
            self.build([0], b'ab')
        (self.root / 'labels/train' / (self.rows[1]['name'] + '.txt')).write_bytes(b'0 .5 .5 .2 .2')
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            self.build([0])

    def test_reject_duplicate_pixels_file(self):
        (self.root / 'images/train' / (self.rows[0]['name'] + '.jpg')).write_bytes(b'b')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.build([0, 1], b'bb')
