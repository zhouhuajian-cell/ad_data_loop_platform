import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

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

    def candidate_fixture(self):
        # Pin synthetic revisions before fault injection, independent of local Git history.
        for group in (qa.CANDIDATE_REPLACEMENTS, qa.CANDIDATE_ADDITIONS):
            pins = {}
            for name in group:
                data = f"fixture revision of {name}".encode()
                self.write(name, data)
                pins[name] = qa.digest(data)
            self.enter_patch(patch.dict(group, pins))
        self.enter_patch(patch.object(qa, "BASELINE_HASH",
                                     qa.digest((self.root / qa.BASELINE).read_bytes())))

    def enter_patch(self, mock):
        mock.start()
        self.addCleanup(mock.stop)

    def test_candidate_is_explicit(self):
        self.candidate_fixture()
        self.assertEqual(qa.preflight(self.root, candidate=True)["errors"], [])
        strict = self.errors()
        self.assertEqual(strict.count(": drift"), 4)
        for name in qa.CANDIDATE_REPLACEMENTS:
            self.assertIn(name + ": drift", strict)

    def test_candidate_rejects_changes_and_missing_additions(self):
        self.candidate_fixture()
        for name in [*qa.CANDIDATE_REPLACEMENTS, "tools/frame_screen.py",
                     "dashboard/center_manifest.py"]:
            self.write(name, b"unreviewed")
        (self.root / "tools/tsr_stop.py").unlink()
        errors = "\n".join(qa.preflight(self.root, candidate=True)["errors"])
        for name in [*qa.CANDIDATE_REPLACEMENTS, "tools/frame_screen.py",
                     "dashboard/center_manifest.py"]:
            self.assertIn(name + ": drift", errors)
        self.assertIn("tools/tsr_stop.py: missing", errors)

    def test_candidate_rejects_rewritten_baseline(self):
        self.candidate_fixture()
        path = self.root / qa.BASELINE
        path.write_bytes(path.read_bytes() + b" ")
        self.assertIn(qa.BASELINE + ": candidate baseline drift",
                      qa.preflight(self.root, candidate=True)["errors"])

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
