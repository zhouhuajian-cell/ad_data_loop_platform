import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from adloop_evidence import read, stats


class EvidenceTests(unittest.TestCase):
    def test_independent_bands(self):
        v=stats(dict(gt=10,located=8,tp_gt=6,pred=5,tp_pred=4))
        self.assertEqual((v['p'],v['r'],v['ceiling']),(.8,.6,.8))
        self.assertEqual((v['missed'],v['wrong']),(2,2))

    def test_empty(self):
        v=stats(dict(gt=0,located=0,tp_gt=0,pred=0,tp_pred=0))
        self.assertIsNone(v['p'])
        self.assertIsNone(v['r'])
        self.assertIsNone(v['ceiling'])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            stats(dict(gt=9,located=5,tp_gt=6,pred=8,tp_pred=7))

    def test_drift(self):
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as d:
            path=Path(d)/'sample'
            path.write_bytes(b'a')
            with self.assertRaises(ValueError):
                read(path,'0'*64)
