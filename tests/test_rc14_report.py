import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from rc14_report import build, metrics


class ReportTests(unittest.TestCase):
    def test_metrics(self):
        v=metrics(dict(gt=5,pred=4,tp_gt=3,tp_pred=1,located=4))
        self.assertEqual((v['p'],v['r'],v['wrong'],v['missed']),(25,60,1,1))
        with self.assertRaises(ValueError):
            metrics(dict(gt=5,pred=1,tp_gt=3,tp_pred=2,located=4))

    def test_report(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as root:
            src=Path(root)/'data.json'
            dest=Path(root)/'report'
            cats=[dict(code=str(i),cn_name='</script><b>') for i in range(35)]
            cats.append(dict(code='Hard_recog',cn_name='hard'))
            z=dict(gt=5,pred=0,tp_gt=0,tp_pred=0,located=2)
            data=dict(taxonomy=cats,countries=['AT','RO'],modes=dict(M='base',J='test'),
                      data={'M':{'AT':{'combined':{'0':z,'Hard_recog':z}}}})
            src.write_text(json.dumps(data))
            build(src,dest)
            with (dest/'classes.csv').open(encoding='utf-8-sig') as f:
                rows=list(csv.reader(f))
            self.assertEqual(len(rows),37*2*4*2+1)
            self.assertEqual(rows[1][-2:],['','0.0'])
            self.assertEqual(rows[36][6],'未测')
            self.assertEqual(rows[-1][6],'未测')
            self.assertNotIn('</script><b>',(dest/'index.html').read_text('utf8'))
            with self.assertRaises(FileExistsError):
                build(src,dest)
