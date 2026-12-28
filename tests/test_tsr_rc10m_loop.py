import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import rc10m_loop as loop


class RC10MLoop(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name)
        (base/'jobs').mkdir()
        (base/loop.VERSION).mkdir()
        state = patch.object(loop, 'BASE', base)
        state.start()
        self.addCleanup(state.stop)
        self.stem = 'rc10m_123456789a_000001'
        self.raw = b'image-data'
        self.sha = hashlib.sha256(self.raw).hexdigest()
        self.image = SimpleNamespace(shape=(1080,1920,3))
        record = dict(path='/data/a.jpg', sha=self.sha, stem=self.stem,
                      country='BR', width=1920, height=1080, model=loop.VERSION,
                      dets=[dict(bbox=[10,10,40,40])])
        loop.save(base/'jobs'/(self.stem+'.json'),record)

    def test_source(self):
        row = loop.restore(self.stem,'/data/a.jpg','BR',self.raw,self.image)
        self.assertEqual(row['dets'][0]['bbox'],[10,10,40,40])

    def test_refuse_stale_or_misrouted_frames(self):
        for path,cc,raw in [('/data/b.jpg','BR',self.raw),('/data/a.jpg','TH',self.raw),
                            ('/data/a.jpg','BR',b'changed')]:
            with self.assertRaises(ValueError):
                loop.restore(self.stem,path,cc,raw,self.image)

    def test_reuse(self):
        loop.save(loop.BASE/loop.VERSION/(self.sha+'.json'),[])
        self.assertEqual(loop.Inference().infer('/data/a.jpg',self.sha),([],True))

    def test_selection(self):
        for name in ['b.png','a.JPG','c.txt']:
            (loop.BASE/name).touch()
        self.assertEqual([p.name for p in loop.files(loop.BASE,1)],['a.JPG'])


if __name__ == '__main__':
    unittest.main()
