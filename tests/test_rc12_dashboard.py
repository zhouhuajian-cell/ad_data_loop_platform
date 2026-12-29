from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image

from tools import rc12_dashboard as dash


def detection(fid, sha):
    return dict(frame_id=fid, render_sha256=sha, model='demo', source_matched=True,
                render_matched=True, source_iou=.6, render_iou=.8, source_score=.9, render_score=.96)


def semantic(fid, sha):
    sign = dict(kind='speed_limit', value=60, unit='km/h', confidence='high')
    return dict(frame_id=fid, render_sha256=sha, original=sign, rendered=sign,
                decision='consistent', reason='测试 </script> & 复核')


class DashboardTests(unittest.TestCase):
    def test_routing(self):
        for key in ('consistent', 'changed_value', 'uncertain', 'conflict'):
            d = detection('a', 'b')
            s = dict(semantic('a', 'b'), decision=key)
            self.assertEqual(dash.classification(d, s), 'reject' if key == 'conflict' else key)
            for side in ('source_matched', 'render_matched'):
                self.assertEqual(dash.classification({**d, side: False}, s), 'reject')
        for invalid in ({'source_matched': 'false'}, {'render_score': float('nan')}):
            with self.assertRaises(ValueError):
                dash.classification({**d, **invalid}, s)

    def test_duplicates_and_traversal(self):
        row = dict(frame_id='a' * 64)
        for items in ([row, row], [dict(frame_id='../a')]):
            with self.assertRaises(ValueError):
                dash.index(items)
        with self.assertRaises(ValueError):
            dash.local('S:/test.html', new=True)


@unittest.skipUnless(os.name == 'nt', 'Windows fixed C: workspace only')
class SyntheticReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=dash.local(Path.cwd()))
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.archive = self.root / '交付 A.zip'
        self.output = self.root / 'review.html'
        with zipfile.ZipFile(self.archive, 'x') as f:
            f.writestr('test.txt', 'synthetic')
        private = self.root / 'rc11-private'
        self.det_path = private / 'rc12/detection.json'
        delivery = self.root / 'platform/数据交付'
        reviewed = delivery / 'RO-890de4a3-语义复核'
        source = delivery / 'RO-890de4a3-P2-原标回流/images'
        package = 'c' * 64
        def save(path, obj):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(obj), encoding='utf-8')
        save(reviewed / 'summary.json', dict(p1=31, review=dict(package=package, source='b'*64,
             selected=30, reviewed=31), trial=dict(attempts=37, trials=32)))
        source.mkdir(parents=True)
        (reviewed / package).mkdir()
        frames, det, sem = [], [], []
        box = [50, 55, 80, 85]
        obj = {'class': 'test', 'source_bbox': box, 'bbox': box}
        for n in range(30):
            path = self.root / 'test.jpg'
            Image.new('RGB', (320, 180), (n * 7, 93, 110)).save(path, quality=100)
            fid = sha256(path.read_bytes()).hexdigest()
            path.rename(source / (fid + '.jpg'))
            render = reviewed / package / (fid + '.jpg')
            Image.new('RGB', (320, 180), (65, 107, n * 6)).save(render)
            sha = sha256(render.read_bytes()).hexdigest()
            alt = dict(synthetic=obj, render_sha256=sha, same_pixels=False)
            frames.append(dict(frame_id=fid, source_sha256=fid, width=320, height=180,
                               scene=dict(review_group='selected'), source_parent=dict(box=box),
                               page=n+1, alternate=alt, neighbors=[]))
            det.append(detection(fid, sha))
            sem.append(semantic(fid, sha))
        sem[1]['decision'] = 'changed_value'
        sem[2]['decision'] = 'uncertain'
        det[3]['source_matched'] = False
        save(self.det_path, dict(rows=det[::-1]))
        save(private / 'rc12/semantics.json', dict(rows=sem))
        frames.append(dict(frame_id='16be65eb27927ee7fcd175b09250dd4713a22b5d4ced38a0c71105d788d48fb9',
                           render_sha256='775a088c81e472560558c788295a8a245f95120d54ed8cf5ceac92489007dd35',
                           page=86, alternate=None, synthetic=dict(rc10m_check=dict(confidence=.97))))
        evidence = private / 'truth/final/evidence.jsonl'
        evidence.parent.mkdir(parents=True)
        evidence.write_text('\n'.join(map(json.dumps, frames)), encoding='utf-8')
        real_pair = dash.pair
        def pair(row, src, out, version):
            if row['page'] == 86:
                return real_pair(frames[0], source, reviewed/package, frames[0]['alternate'])
            return real_pair(row, src, out, version)
        mock = patch.object(dash, 'pair', pair)
        mock.start()
        self.addCleanup(mock.stop)

    def test_generate(self):
        counts = dash.build(self.root, self.output, self.archive)
        self.assertEqual(counts, dict(consistent=27, changed_value=1, uncertain=1, reject=1))
        text = self.output.read_text(encoding='utf-8')
        self.assertEqual(text.count('data:image/jpeg;base64,'), 62)
        self.assertIn('%20A.zip', text)
        self.assertNotIn('测试 </script>', text)
        self.assertNotIn('__REPORT_JSON__', text)
        with self.assertRaises(ValueError):
            dash.build(self.root, self.output, self.archive)

    def test_reject_mismatched_versions(self):
        data = dash.load(self.det_path)
        data['rows'][0]['render_sha256'] = '0' * 64
        self.det_path.write_text(json.dumps(data), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '版本不匹配'):
            dash.build(self.root, self.output, self.archive)
        self.assertFalse(self.output.exists())
