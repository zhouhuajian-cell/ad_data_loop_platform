import json
from pathlib import Path
import tempfile
import unittest

from tools import centers_preflight as qa


class ReleaseChecks(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in qa.EXPECTED | {qa.BUMP, qa.BASELINE, "frontend/index.html"}:
            self.write(name, (qa.ROOT / name).read_bytes())
        self.write(qa.ASSETS + "main.js", b'import("./lazy.js")')
        self.write(qa.ASSETS + "lazy.js", b'import "./main.js"')
        self.write(qa.ASSETS + "main.css", b"body{}")
        html = ''.join(f'<script src="{entry}"></script>' for entry in qa.ENTRIES)
        html += '<script src="/v2/assets/main.js"></script>'
        html += '<link rel="stylesheet" href="/v2/assets/main.css">'
        self.write(qa.INDEX, html.encode())
        baseline = json.loads((self.root / qa.BASELINE).read_bytes())
        for name in qa.EXPECTED:
            baseline["files"][name]["integrated"] = qa.digest((self.root / name).read_bytes())
        self.write(qa.BASELINE, json.dumps(baseline).encode())

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data)

    def errors(self):
        return "\n".join(qa.preflight(self.root)["errors"])

    def test_cycle(self):
        report = qa.preflight(self.root)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["assets"], 3)

    def test_missing_and_drift(self):
        (self.root / "dashboard/static/tsr-loop/country.js").unlink()
        (self.root / (qa.ASSETS + "lazy.js")).unlink()
        self.write("dashboard/server.py", b"changed")
        self.write(qa.BUMP, b"changed")
        errors = self.errors()
        for fragment in ("country.js: missing", "lazy.js: missing", "server.py: drift",
                         "bump-quality.js: drift", "missing /static/bump-quality.json"):
            self.assertIn(fragment, errors)

    def test_entries(self):
        for name in (qa.INDEX, "frontend/index.html"):
            self.write(name, b"<!-- <script src='/static/bump-quality.js'></script> -->")
        errors = self.errors()
        for name in (qa.INDEX, "frontend/index.html"):
            for entry in qa.ENTRIES:
                self.assertIn(f"{name}: expected one {entry}", errors)
        self.assertIn("missing .css reference", errors)
        self.assertIn("missing .js reference", errors)

    def test_invalid_inventory(self):
        self.write(qa.BASELINE, b'{"files":{"../outside":{}}}')
        self.assertIn("unexpected baseline inventory", self.errors())

    def test_invalid_asset(self):
        self.write(qa.INDEX, b'<script src="/v2/assets/../../outside.js"></script>')
        self.assertIn("invalid asset", self.errors())


class Recovery(unittest.TestCase):
    def test_repeat(self):
        for _ in range(2):
            report = qa.rehearsal()
            self.assertGreater(report["wal_bytes"], 0)
            self.assertEqual(report["source_revision"], 2)
            self.assertEqual(report["restored_revision"], 1)
            self.assertTrue(report["overwrite_rejected"])
            self.assertEqual(report["tamper_rejected"], qa.PAYLOAD)

    def test_revision_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            with qa.closing(qa.sqlite3.connect(folder / "tasks.sqlite")) as db:
                db.executescript("CREATE TABLE tasks(revision); INSERT INTO tasks VALUES(1);")
            (folder / "state.json").write_bytes(b'{"revision":2}')
            with self.assertRaisesRegex(ValueError, "snapshot mismatch"):
                qa.validate(folder)


if __name__ == "__main__":
    unittest.main()
