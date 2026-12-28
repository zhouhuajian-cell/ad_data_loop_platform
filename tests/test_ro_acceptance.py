import gzip
import hashlib
import json
import unittest
from unittest.mock import Mock, patch

from tools import ro_acceptance as qa


BASE = "http://127.0.0.1:18763"


def bind(row, item):
    payload = json.dumps([qa.MODEL, 0.89, item], sort_keys=True).encode()
    row["target_id"] = hashlib.sha256(payload).hexdigest()


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        sha = hashlib.sha256(b"synthetic source").hexdigest()
        self.key = key = "ro_" + sha
        self.jpeg = b"\xff\xd8placeholder\xff\xd9"
        stem = "rc10m_890de4a3a0_000003"
        name = "42_1704067200123_0.jpg"
        self.row = dict(qa.CONTEXT, id=key, image_sha256=sha, asset_sha256=sha,
                        task_id=qa.TASK, source_id="frame_screen", origin="real",
                        asset_key=name, target_id="box", eligible=True, readable=True,
                        name=name, camera=qa.CAMERA, frame=42, captured_at="2024-01-01T00:00:00.123Z",
                        path=f"{qa.ROOT}/0916-2/vin/{qa.CAMERA}/clip/{name}",
                        decision="pending", review_id="pending", selected=False, included=False)
        self.item = dict(width=1920, height=1080, score=.99, sim_stem=stem, image_sha256=sha,
                         thumb_sha256=hashlib.sha256(self.jpeg).hexdigest(),
                         boxes=[dict(box=[0, 0, 1920, 1080], score=.99, usable=True),
                                dict(box=[1, 2, 3, 4], score=.9, usable=True)])
        bind(self.row, self.item)
        self.summary = dict(task_id=qa.TASK, model=qa.MODEL, cut=.89, state="running",
                            planned=8, scanned=4, matched=2, available=1, excluded=1,
                            reasons={"invalid": 1}, sim_ready=1)
        self.detail = dict(ok=True, id="test", items=[self.row], selected_count=0, approved_count=0,
                           requirement=dict(qa.CONTEXT, quantity=4, min_real_pct=75, max_synthetic_pct=25),
                           quota=dict(real=0, synthetic=0, gap=4, real_needed=3, synthetic_remaining=1))
        self.health = dict(ok=True, sandbox=True, demo=False)
        self.routes = {"health": self.health, "requirements/test": self.detail,
                       "ro-evidence": dict(ok=True, summary=self.summary, items={key: self.item}),
                       "ro-images/" + key: self.jpeg}
        patcher = patch.object(qa.http.client, "HTTPConnection")
        self.client = patcher.start()
        self.addCleanup(patcher.stop)
        self.conn = self.client.return_value
        self.conn.getresponse.side_effect = self.respond

    def respond(self):
        method, path = self.conn.request.call_args.args
        self.assertEqual(method, "GET")
        self.assertEqual(self.client.call_args.args, ("127.0.0.1", 18763))
        obj = self.routes[path.removeprefix("/api/centers/")]
        response = Mock(status=200)
        response.getheader.side_effect = {"Content-Encoding": "gzip", "Content-Type": "image/jpeg"}.get
        response.read.return_value = gzip.compress(obj if isinstance(obj, bytes) else json.dumps(obj).encode())
        return response

    def run_check(self):
        return qa.accept(BASE, "test")

    def test_partial(self):
        result = self.run_check()
        self.assertTrue(result["partial"])
        self.assertFalse(result["ground_truth_verified"])
        self.assertEqual(result["progress"], .5)
        self.assertEqual(result["usable_boxes"], 2)
        self.assertEqual(result["samples"][0]["image_sha256"], self.key[3:])
        self.assertEqual(result["approved_selected"], 0)

    def test_existing_reviews(self):
        self.summary.update(state="review", scanned=8)
        self.row.update(decision="withdrawn", review_id="audit")
        self.assertFalse(self.run_check()["partial"])
        self.row.update(decision="approved", selected=True, included=True)
        self.detail.update(approved_count=1, selected_count=1)
        self.detail["quota"].update(real=1, gap=3, real_needed=2)
        self.assertEqual(self.run_check()["approved_selected"], 1)

    def test_isolation(self):
        for base in ("https://127.0.0.1:80", "http://localhost:80", BASE + "@example.org",
                     BASE + "/extra", "http://[::1]:80", "http://127.0.0.1:65536"):
            self.assertRaises(ValueError, qa.accept, base, "test")
        self.assertRaises(ValueError, qa.accept, BASE, "../other")
        self.client.assert_not_called()
        self.health.update(demo=True)
        self.assertRaises(ValueError, self.run_check)
        self.assertEqual(self.conn.request.call_count, 1)
        self.conn.getresponse.side_effect = lambda: Mock(status=302)
        self.assertRaises(ValueError, self.run_check)
        self.assertEqual(self.conn.request.call_count, 2)

    def test_corruption(self):
        for obj, key, bad in [
            (self.health, "sandbox", 1), (self.detail["requirement"], "country", "DE"),
            (self.row, "source_id", "demo"), (self.row, "frame", 41),
            (self.row, "path", self.row["path"].replace("0916-2", "../0916-2")),
            (self.row, "asset_sha256", "a"*64), (self.row, "included", True),
            (self.item, "image_sha256", "a"*64), (self.routes, "ro-images/" + self.key, b"wrong"),
            (self.item, "sim_stem", None), (self.item["boxes"][0], "box", [1, 2, 1921, 3]),
            (self.summary, "sim_ready", 2), (self.summary, "reasons", {}),
            (self.summary, "matched", 3), (self.detail["quota"], "real_needed", 4),
            (self.detail, "items", [self.row, self.row]),
        ]:
            with self.subTest(key=key), patch.dict(obj, {key: bad}):
                self.assertRaises(ValueError, self.run_check)

    def test_stem_and_usable(self):
        prefix = "rc10m_890de4a3a0_"
        for stem in (self.row["name"][:-4], "rc10m_890de4a3a1_000001", prefix + "000004",
                     prefix + "00001", prefix + "0000001", prefix + "00000１", None):
            with self.subTest(stem=stem):
                self.item["sim_stem"] = stem
                bind(self.row, self.item)
                with self.assertRaisesRegex(ValueError, "仿真关联"):
                    self.run_check()
        self.item["sim_stem"] = prefix + "000000"
        self.item["boxes"][0]["usable"] = False
        bind(self.row, self.item)
        self.assertEqual(self.run_check()["usable_boxes"], 1)
        self.item["boxes"][1]["usable"] = False
        bind(self.row, self.item)
        with self.assertRaisesRegex(ValueError, "无可用框"):
            self.run_check()

    def test_stale_target_binding(self):
        for obj, field, value in [(self.item, "sim_stem", "rc10m_890de4a3a0_000001"),
                                  (self.item["boxes"][0], "usable", False),
                                  (self.item["boxes"][1], "box", [1, 2, 4, 5]),
                                  (self.item, "thumb_sha256", "f" * 64)]:
            with self.subTest(field=field), patch.dict(obj, {field: value}):
                with self.assertRaisesRegex(ValueError, "target_id"):
                    self.run_check()

    def test_sample_limit_and_full_metadata_check(self):
        self.summary.update(planned=20, scanned=18, matched=13, available=12)
        items = self.routes["ro-evidence"]["items"]
        for i in range(11):
            digest = hashlib.sha256(str(i).encode()).hexdigest()
            key = "ro_" + digest
            name = f"{i}_1704067200123_0.jpg"
            self.detail["items"].append(dict(
                self.row, id=key, asset_sha256=digest, image_sha256=digest,
                frame=i, asset_key=name, name=name, path=self.row["path"].replace(self.row["name"], name)))
            items[key] = dict(self.item, image_sha256=digest, sim_stem=None,
                              boxes=[dict(self.item["boxes"][0], usable=False)])
            bind(self.detail["items"][-1], items[key])
            self.routes["ro-images/" + key] = self.jpeg
        with patch.dict(items[key], sim_stem=self.item["sim_stem"], boxes=self.item["boxes"]):
            with patch.dict(self.detail["items"][-1]):
                bind(self.detail["items"][-1], items[key])
                with self.assertRaisesRegex(ValueError, "stem 冲突"):
                    self.run_check()
        samples = self.run_check()["samples"]
        self.assertEqual(len(samples), 10)
        self.detail["items"].reverse()
        self.assertEqual(samples, self.run_check()["samples"])
        missed = set(items) - {"ro_" + s["image_sha256"] for s in samples}
        items[missed.pop()]["score"] = .7
        self.assertRaises(ValueError, self.run_check)
