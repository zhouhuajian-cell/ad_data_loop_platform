import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from dashboard.center_api import dispatch


class CentersTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.line = dict(project="demo", demand_id="d", revision="1", line_id="l",
                         country="RO", target="交通标牌", scene="前视", quantity=4,
                         min_real_pct=75, max_synthetic_pct=25, acceptance="manual",
                         output_format="jpg", owner="abc", deadline="2027-01-01")
        self.ids = ["real-1", "real-2", "real-3", "real-copy", "sim-1", "sim-2"]
        self.rows = [dict(id=k, name=k, path=k, camera="cam", captured_at="now",
                          source_id=k, asset_key=k, frame=0, asset_sha256=str(n)*64,
                          image_sha256=str(1 if n == 4 else n)*64,
                          country="DE" if k == "other" else "RO", scene="前视", target="交通标牌",
                          origin="synthetic" if k.startswith("sim") else "real",
                          target_id="t", task_id="job", review_id="none", decision="pending",
                          readable=k != "bad", eligible=k != "blocked")
                     for n, k in enumerate(self.ids + ["blocked", "bad", "other"], 1)]
        loader = patch("dashboard.center_api._inventory", return_value=self.rows)
        self.loader = loader.start()
        self.addCleanup(loader.stop)
        self.base = "/api/centers/requirements"
        self.path = "/" + self.call("", requirement=self.line)["id"]
        self.review = dict(reviewer="人", note="复核", decision="approved")

    def call(self, suffix, status=200, **body):
        code, result = dispatch(self.root, "POST" if body else "GET", self.base + suffix, {}, body)
        self.assertEqual(code, status, result)
        self.assertEqual(result["ok"], code == 200)
        if code != 200:
            self.assertTrue(result["error"])
        return result

    def test_creation(self):
        self.assertEqual(self.path, "/" + self.call("", requirement=self.line)["id"])
        self.call("", 409, requirement=dict(self.line, quantity=1))
        for change in [dict(deadline="2027-02-29"), dict(quantity=True), dict(revision=2),
                       dict(path="x"), dict(min_real_pct=101)]:
            self.call("", 400, requirement=dict(self.line, **change))
        self.assertEqual(len(self.call("")["items"]), 1)
        self.assertEqual(len(self.call(self.path)["items"]), 8)

    def test_freeze(self):
        p = self.path
        self.call(p+"/freeze", 400, version=1)
        self.call(p+"/select", version=1, ids=self.ids)
        current = self.call(p+"/review", version=2, ids=self.ids, **self.review)
        self.assertEqual(current["approved_count"], 6)
        self.assertEqual(current["quota"], dict(real=3, synthetic=1, gap=0, real_needed=0,
                                                synthetic_remaining=0))
        self.assertIn("duplicate_image", [i["reason"] for i in current["items"]])
        frozen = self.call(p+"/freeze", version=3)
        url = "/manifests/" + frozen["manifest_id"]
        original = self.call(p+url)
        self.assertFalse(original["training_eligible"])
        self.assertEqual(len(original["items"]), 4)
        again = self.call(p+"/freeze", version=frozen["version"])
        self.assertEqual(again["manifests"], frozen["manifests"])
        withdrawn = self.call(p+"/review", version=again["version"], ids=["real-2"],
                              **dict(self.review, decision="withdrawn"))
        self.assertEqual(withdrawn["quota"], dict(real=2, synthetic=1, gap=1, real_needed=1,
                                                  synthetic_remaining=0))
        self.assertEqual(len(self.call(p+"/freeze", version=withdrawn["version"])["manifests"]), 2)
        new = self.call("", requirement=dict(self.line, revision="2"))
        self.assertEqual(new["selected_count"], 0)
        self.assertTrue(all(i["decision"] == "pending" for i in new["items"]))
        self.call("/"+new["id"]+url, 404)
        self.loader.side_effect = ValueError()
        self.assertEqual(self.call(p+url), original)
        self.call(p, 400)

    def test_atomic(self):
        p = self.path
        for key in ("other", "unknown"):
            self.call(p+"/select", 400, version=1, ids=["real-1", key])
        self.call(p+"/select", version=1, ids=["real-1", "blocked", "bad"])
        self.call(p+"/review", 409, version=1, ids=["real-1"], **self.review)
        for key in ("blocked", "bad", "real-2"):
            self.call(p+"/review", 400, version=2, ids=["real-1", key], **self.review)
        self.assertEqual(self.call(p)["approved_count"], 0)
        self.call(p+"/review", version=2, ids=["real-1"]*2, **self.review)
        self.rows[0]["image_sha256"] = "a"*64
        summary = self.call("")["items"][0]
        self.assertEqual(summary["approved_count"], 0)
        selected = self.call(p+"/select", version=summary["version"], ids=["real-1"])
        rejected = self.call(p+"/review", version=selected["version"], ids=["real-1"],
                             **dict(self.review, decision="rejected"))
        self.assertEqual(self.call(p+"/select", version=rejected["version"], ids=[])["selected_count"], 0)
        db = sqlite3.connect(self.root/"centers.sqlite3")
        self.addCleanup(db.close)
        self.assertEqual(db.execute("SELECT decision,note FROM reviews ORDER BY seq").fetchall(),
                         [("approved", "复核"), ("rejected", "复核")])

    def test_inventory_guard(self):
        p = self.path
        current = self.call(p)
        for n, (field, value) in enumerate([("image_sha256", "a"*64), ("asset_sha256", "b"*64),
                                            ("eligible", False), ("readable", False)]):
            selected = self.call(p+"/select", version=current["version"], ids=["real-1"])
            approved = self.call(p+"/review", version=selected["version"], ids=["real-1"], **self.review)
            frozen = self.call(p+"/freeze", version=approved["version"])
            url = p+"/manifests/"+frozen["manifest_id"]
            original = self.call(url)
            version = frozen["version"]
            self.rows[0][field] = value
            if n % 2:
                self.assertEqual(self.call(p)["version"], version + 1)
            self.call(p+"/review", 409, version=version, ids=["real-1"], **self.review)
            self.call(p+"/select", 409, version=version, ids=[])
            self.call(p+"/freeze", 409, version=version)
            current = self.call(p)
            self.assertEqual(current["version"], version + 1)
            self.assertEqual(self.call("")["items"][0]["version"], current["version"])
            self.assertEqual(current["quota"]["real"], 0)
            self.assertEqual(self.call(url), original)
            if n < 2:
                self.assertFalse(current["items"][0]["selected"])
                self.assertEqual(current["items"][0]["decision"], "pending")
                self.call(p+"/review", 400, version=current["version"], ids=["real-1"], **self.review)
            else:
                self.assertTrue(current["items"][0]["selected"])
                self.call(p+"/review", 400, version=current["version"], ids=["real-1"], **self.review)
                self.rows[0][field] = True
                current = self.call(p)

    def test_order_and_unrelated_inventory(self):
        self.rows.reverse()
        self.rows[0]["eligible"] = False  # other country
        self.rows[1] = dict(reversed(list(self.rows[1].items())))
        self.assertEqual(self.call(self.path)["version"], 1)
        self.call(self.path+"/select", version=1, ids=["real-1"])

    def test_legacy_selection(self):
        p = self.path
        self.call(p+"/select", version=1, ids=["real-1"])
        self.call(p+"/review", version=2, ids=["real-1"], **self.review)
        frozen = self.call(p+"/freeze", version=3)
        url = p+"/manifests/"+frozen["manifest_id"]
        original = self.call(url)
        db = sqlite3.connect(self.root/"centers.sqlite3")
        try:
            db.executescript("""
                DROP TABLE inventory_state;
                ALTER TABLE selections RENAME TO bound;
                CREATE TABLE selections(rid TEXT, item TEXT, PRIMARY KEY(rid,item));
                INSERT INTO selections SELECT rid,item FROM bound;
                DROP TABLE bound;
            """)
        finally:
            db.close()
        self.assertEqual(self.call(url), original)
        self.call(p+"/review", 409, version=frozen["version"], ids=["real-1"], **self.review)
        refreshed = self.call(p)
        self.assertEqual(refreshed["version"], frozen["version"] + 1)
        self.assertEqual(refreshed["selected_count"], 0)
        self.assertEqual(refreshed["items"][0]["decision"], "approved")
        self.assertEqual(self.call(p), refreshed)

    def test_concurrent(self):
        def write(key):
            return dispatch(self.root, "POST", self.base+self.path+"/select", {},
                            dict(version=1, ids=[key]))[0]
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(write, self.ids[:2])), [200, 409])
        self.assertEqual(self.call(self.path)["selected_count"], 1)
