import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from tools.tsr_p0_queue import Queue
from tools.tsr_p0_server import make_server


class DashboardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        page = self.root / "page.html"
        page.write_bytes(b"<main>dashboard</main>")
        self.server = make_server(self.root, page, 0)
        self.addCleanup(self.server.server_close)
        thread = threading.Thread(target=self.server.serve_forever, args=(0.02,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.origin = "http://127.0.0.1:%d" % self.server.server_port
        self.report = dict(job_id="a", controls=True, state="running", counts={"scanned": 2})
        self.write("summary.json", self.report)

    def write(self, name, obj):
        (self.root / name).write_text(json.dumps(obj), encoding="utf-8")

    def request(self, path="/api/summary", body=None, **headers):
        conn = HTTPConnection(*self.server.server_address, timeout=3)
        try:
            if body is None:
                conn.request("GET", path, headers=headers)
            else:
                headers.setdefault("Content-Type", "application/json")
                conn.request("POST", path, json.dumps(body), headers)
            response = conn.getresponse()
            self.assertEqual(response.getheader("X-Content-Type-Options"), "nosniff")
            data = response.read()
            if response.getheader("Content-Type").startswith("application/json"):
                data = json.loads(data)
            return response.status, data
        finally:
            conn.close()

    def queue(self):
        q = Queue(self.root / "queue.db")
        self.addCleanup(q.close)
        for job in ("a", "b"):
            q.enqueue(job, [{"frame_id": "0" * 64}])
        self.write("job.json", dict(job_id="a", controls=True))
        return q

    def test_static(self):
        self.report["source_job"] = "</script><script>alert(1)</script>"
        self.write("summary.json", self.report)
        self.assertEqual(self.request("/"), (200, b"<main>dashboard</main>"))
        self.assertEqual(self.request(), (200, dict(self.report, controls=False)))
        self.assertEqual(self.request("/api/stop", {"job_id": "a"}, Origin=self.origin)[0], 403)
        self.assertFalse((self.root / "queue.db").exists())
        for path in ("/job.json", "/../page.html", "/%2e%2e/summary.json", "/queue.db"):
            self.assertEqual(self.request(path)[0], 404)

    def test_controls(self):
        q = self.queue()
        stop = "/api/stop"
        job = {"job_id": "a"}
        for headers in ({}, {"Origin": "null"}, {"Origin": "https://evil.invalid"},
                        {"Origin": self.origin, "Host": "evil.invalid"}):
            self.assertEqual(self.request(stop, job, **headers)[0], 403)
        self.assertEqual(self.request(stop, {"job_id": "b"}, Origin=self.origin)[0], 403)
        self.assertEqual(self.request(stop, dict(job, path="x"), Origin=self.origin)[0], 400)
        self.assertEqual(self.request()[1]["state"], "running")
        self.assertEqual(self.request(stop, job, Origin=self.origin)[0], 200)
        self.assertIsNone(q.claim("a", "test"))
        self.assertIsNotNone(q.claim("b", "test"))
        self.assertEqual(self.request()[1]["state"], "stopped")
        self.assertEqual(self.request("/api/resume", job, Origin=self.origin)[0], 200)
        self.assertIsNotNone(q.claim("a", "test"))
        self.assertEqual(self.request()[1]["state"], "running")

    def test_progress_and_permissions(self):
        self.queue()
        (self.root / "summary.json").rename(self.root / "progress.json")
        self.assertTrue(self.request()[1]["controls"])
        for flag in (1, False, "true"):
            self.write("job.json", dict(job_id="a", controls=flag))
            self.assertFalse(self.request()[1]["controls"])
            self.assertEqual(self.request("/api/stop", {"job_id": "a"}, Origin=self.origin)[0], 403)
        self.write("summary.json", dict(self.report, job_id="b"))
        self.assertEqual(self.request()[0], 503)
        (self.root / "summary.json").write_bytes(b"{")
        self.assertEqual(self.request()[0], 503)
        self.write("summary.json", self.report)
        self.assertEqual(self.request()[0], 200)
