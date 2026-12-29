import hashlib
import io
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc11_gallery import project, frame_stats
from rc11_images import store


class GalleryChecks(unittest.TestCase):
    def test_one_to_one_and_ignore(self):
        on = [0,0,40,40]
        rear = [100,100,160,160]
        gt = [on,[160,161,190,191]]
        labels = dict(front=gt,ignore=[on,rear])
        rows = [dict(box=on,score=.99),dict(box=on,score=.89),dict(box=rear,score=.90),dict(box=gt[1],score=.886)]
        visible = project(labels,rows,.89)
        self.assertEqual([x['g'] for x in visible],[0,None])
        self.assertEqual(frame_stats(gt,visible),dict(image=[1,0,0],box=[1,1,1]))
        self.assertEqual(frame_stats(gt,[visible[1]]),dict(image=[0,1,1],box=[0,1,2]))
        self.assertEqual(frame_stats([],[]),dict(image=[0,0,0],box=[0,0,0]))

    def test_image_stream_is_bound_to_report(self):
        src = b'fixture'
        pack = struct.pack('>I',len(src))+src
        rows = [dict(sha=hashlib.sha256(src).hexdigest(),name='XX7')]
        with tempfile.TemporaryDirectory() as root:
            out = Path(root)
            store(io.BytesIO(pack),rows,out)
            self.assertEqual((out/'XX7.jpg').read_bytes(),src)
            with self.assertRaises(ValueError):
                store(io.BytesIO(pack+b'x'),rows,out)
            with self.assertRaises(ValueError):
                store(io.BytesIO(pack[:-1]),rows,out)
            (out/'XX7.jpg').write_bytes(b'updated')
            with self.assertRaises(ValueError):
                store(io.BytesIO(pack),rows,out)
            self.assertEqual((out/'XX7.jpg').read_bytes(),b'updated')


if __name__=='__main__':
    unittest.main()
