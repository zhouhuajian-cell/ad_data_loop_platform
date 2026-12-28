import concurrent.futures
import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from tools import ro_blind_server as api

ID = "a" * 64
BOX = [0, 0, 1920, 1080]


def save(status="empty", boxes=None, revision=0):
    return dict(id=ID, revision=revision,
                record=dict(status=status, boxes=boxes or [], ignore=[BOX]))


class ServerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "state.json"
        (self.root / (ID + ".jpg")).write_bytes(b"synthetic")
        (self.root / "private.jpg").write_bytes(b"hidden")
        self.start()
        self.addCleanup(self.stop)

    def start(self):
        self.server = api.Server(self.root, self.path, 0)
        self.host = "127.0.0.1:%d" % self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, args=(0.01,))
        self.thread.start()

    def stop(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()

    def request(self, path="/api/state", data=None, code=200, **headers):
        conn = http.client.HTTPConnection(self.host, timeout=3)
        try:
            defaults = {"Content-Type": "application/json", "Origin": "http://" + self.host}
            defaults.update(headers)
            if defaults["Origin"] is None:
                del defaults["Origin"]
            conn.request("GET" if data is None else "POST", path,
                         None if data is None else json.dumps(data), defaults)
            res = conn.getresponse()
            body = res.read()
            self.assertEqual(res.status, code, body)
            if res.getheader("Content-Type").startswith("application/json"):
                body = json.loads(body)
            if code >= 400:
                self.assertRegex(body["error"], "[一-龥]")
            return body
        finally:
            conn.close()

    def test_routes(self):
        self.assertEqual(self.request()["ids"], [ID])
        self.assertEqual(self.request("/frames/" + ID + ".jpg"), b"synthetic")
        with patch.object(api, "INDEX", self.root / "mock.html"):
            api.INDEX.write_bytes(b"mock")
            self.assertEqual(self.request("/"), b"mock")
        for path in ("/state.json", "//api/state", "/frames/private.jpg",
                     "/frames/../state.json", "/frames/%2e%2e/state.json", "/api/state?x"):
            self.request(path, code=404)
        self.request(Host="localhost", code=403)
        for origin in (None, "null", "http://localhost", "http://" + self.host + ".evil"):
            self.request("/api/save", save(), 403, Origin=origin)
        self.request("/api/save", save(), 415, **{"Content-Type": "text/plain"})

    def test_validation(self):
        for data in [save("positive"), save("empty", [BOX]), save("other"),
                     save(revision=False), dict(save(), id="b"*64), dict(save(), extra=1),
                     dict(save(), record={}), [], "bad"]:
            self.request("/api/save", data, 400)
        for box in ([False, 0, 1, 1], [0, 0, 1.0, 1], [1, 1, 1, 2], [1, 2, 3],
                    [-1, 0, 1, 1], [0, 0, 1921, 1], [0, 0, 1, 1081]):
            data = save()
            data["record"]["ignore"] = [box]
            self.request("/api/save", data, 400)
        self.assertEqual(self.request()["revision"], 0)

    def test_freeze(self):
        for rev, status in enumerate(("pending", "uncertain", "positive")):
            self.request("/api/freeze", dict(revision=rev), 409)
            self.request("/api/save", save(status, [BOX], rev))
        self.request("/api/freeze", dict(revision=2), 409)
        frozen = self.request("/api/freeze", dict(revision=3))
        self.assertTrue(frozen["frozen"])
        self.assertEqual(frozen["revision"], 4)
        self.stop()
        self.start()
        self.request("/api/save", save(revision=4), 409)
        self.request("/api/freeze", dict(revision=4), 409)
        self.assertEqual(self.request(), frozen)
        self.assertEqual(json.loads(self.path.read_bytes()), frozen)

    def test_atomic(self):
        before = self.request()
        with patch.object(api.os, "replace", side_effect=OSError):
            self.request("/api/save", save(), 500)
        self.assertEqual(self.request(), before)
        self.assertEqual(json.loads(self.path.read_bytes()), before)

    def test_concurrent(self):
        with self.assertRaises(OSError):
            api.Store(self.root, self.path)

        def write(_):
            conn = http.client.HTTPConnection(self.host, timeout=3)
            try:
                conn.request("POST", "/api/save", json.dumps(save()),
                             {"Origin": "http://" + self.host, "Content-Type": "application/json"})
                res = conn.getresponse()
                res.read()
                return res.status
            finally:
                conn.close()

        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(write, range(2))), [200, 409])
        self.assertEqual(self.request()["revision"], 1)
        self.request("/api/freeze", dict(revision=1))

    def test_changed_manifest(self):
        (self.root / ("b"*64 + ".jpg")).write_bytes(b"mock")
        self.stop()
        with self.assertRaises(api.Invalid):
            api.Store(self.root, self.path)
