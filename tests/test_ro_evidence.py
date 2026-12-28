import gzip
import hashlib
import io
import json
import tempfile
import unittest
from http.client import HTTPResponse
from pathlib import Path
from unittest.mock import Mock, patch

from dashboard import ro_evidence as ro
from tools.centers_preview import build_server


META = '/api/centers/ro-evidence'
KEY = 'ro_' + 'a' * 64
IMAGE = '/api/centers/ro-images/' + KEY
JPEG = b'\xff\xd8\xff' + b'x' * 2048 + b'\xff\xd9'


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'local'
        dist = Path(tmp.name) / 'dist'
        dist.mkdir()
        (dist / 'index.html').touch()
        self.thumb = self.root / 'thumbs' / (KEY[3:] + '.jpg')
        self.thumb.parent.mkdir(parents=True)
        self.thumb.write_bytes(JPEG)
        self.meta = self.root / 'ro-evidence.json'
        self.item = dict(image_sha256=KEY[3:], thumb_sha256=hashlib.sha256(JPEG).hexdigest(),
                         width=1920, height=1080, score=.95, sim_stem=None,
                         boxes=[dict(box=[1, 2, 3, 4], score=.95, usable=False)] * 30)
        self.data = dict(summary=dict(task_id=ro.TASK, available=1), items={KEY: self.item})
        self.save()
        self.dispatch = Mock(return_value=(200, dict(ok=True, items=['a' * 2048])))
        with patch('tools.centers_preview.ThreadingHTTPServer') as server:
            build_server(self.root, dist, self.dispatch)
            address, self.handler = server.call_args.args
            self.assertEqual(address[0], '127.0.0.1')

    def save(self):
        tmp = self.meta.with_suffix('.tmp')
        tmp.write_text(json.dumps(self.data), encoding='utf8')
        tmp.replace(self.meta)

    def request(self, path, status=200, headers='', method='GET', host='127.0.0.1:18762'):
        raw = f'{method} {path} HTTP/1.1\r\nHost: {host}\r\n{headers}\r\n\r\n'
        sock = Mock()
        sock.makefile.return_value = io.BytesIO(raw.encode())
        output = io.BytesIO()
        sock.sendall.side_effect = output.write
        with patch.object(self.handler, 'log_message'):
            self.handler(sock, ('127.0.0.1', 1), Mock(server_port=18762))
        sock.makefile.return_value = io.BytesIO(output.getvalue())
        response = HTTPResponse(sock)
        response.begin()
        body = response.read()
        self.assertEqual(response.status, status)
        self.assertEqual(len(body), int(response.headers['Content-Length']))
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        if status != 200:
            self.assertFalse(json.loads(body)['ok'])
            self.assertNotIn(str(self.root).encode(), body)
        return response.headers, body

    def test_thumbnails_cannot_be_static_assets(self):
        (self.thumb.parent / 'index.html').touch()
        with self.assertRaises(ValueError), patch('tools.centers_preview.ThreadingHTTPServer'):
            build_server(self.root, self.thumb.parent, self.dispatch)

    def test_cache_and_reverification(self):
        with patch.object(ro, '_parse', wraps=ro._parse) as parse:
            self.assertEqual(json.loads(self.request(META)[1]), dict(ok=True, **self.data))
            headers, raw = self.request(IMAGE, headers='Accept-Encoding: gzip')
            self.assertEqual(headers['Content-Type'], 'image/jpeg')
            self.assertEqual(raw, JPEG)
            self.thumb.write_bytes(JPEG.replace(b'x', b'y'))
            self.request(IMAGE, 404)
            self.thumb.unlink()
            self.request(IMAGE, 404)
            self.assertEqual(parse.call_count, 1)
            self.item['score'] = .96
            self.save()
            self.assertEqual(json.loads(self.request(META)[1])['items'][KEY]['score'], .96)
            self.assertEqual(parse.call_count, 2)
        self.meta.unlink()
        self.assertEqual(json.loads(self.request(META)[1]), dict(ok=True, summary=None, items={}))

    def test_demo_and_mismatch(self):
        self.request(IMAGE)
        marker = self.root / 'demo.marker'
        marker.write_text('centers-demo-v1')
        self.request(IMAGE, 404)
        self.assertIsNone(json.loads(self.request(META)[1])['summary'])
        marker.unlink()
        self.item['image_sha256'] = 'b' * 64
        self.save()
        self.request(IMAGE, 500)
        self.meta.write_text('broken')
        self.request(META, 500)

    def test_routes(self):
        for suffix in ['.jpg', '/x', 'A', ':data']:
            self.request(IMAGE + suffix, 404)
        self.request(IMAGE[:-1] + 'b', 404)
        for suffix in ['?path=file', '%2f..%2fsecret', '%00', '%5c']:
            self.request(IMAGE + suffix, 400)
        self.request(META, 403, host='outside.example')
        self.request(IMAGE, 403, 'Origin: https://outside.example')
        self.request(IMAGE, 403, 'Sec-Fetch-Site: cross-site')
        self.request(META, 415, method='POST')
        self.dispatch.assert_not_called()

    def test_links(self):
        for path, status in [(self.thumb, 404), (self.thumb.parent, 404), (self.meta, 500)]:
            other = path.with_suffix('.other')
            path.rename(other)
            try:
                path.symlink_to(other, target_is_directory=other.is_dir())
            except OSError as exc:
                self.skipTest(str(exc))
            self.request(IMAGE, status)
            path.unlink()
            other.rename(path)

    def test_compression(self):
        for path in (META, '/api/centers/requirements'):
            headers, raw = self.request(path, headers='Accept-Encoding: gzip;q=0')
            self.assertNotIn('Content-Encoding', headers)
            headers, packed = self.request(path, headers='Accept-Encoding: br, GZip;q=0.8')
            self.assertEqual(headers['Content-Encoding'], 'gzip')
            self.assertEqual(headers['Vary'], 'Accept-Encoding')
            self.assertEqual(gzip.decompress(packed), raw)
