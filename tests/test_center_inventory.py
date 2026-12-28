import json
from dataclasses import fields
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from dashboard.center_inventory import import_frame_screen, load_inventory, seed_demo
from dashboard.center_manifest import Candidate, Requirement, freeze


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "out"
        self.inventory = self.root / "inventory.json"
        self.task = self.base / "task-123"
        self.task.mkdir()
        self.context = dict(source_id="camera-1", origin="real", country="RO", scene="前视",
                            camera="front", captured_at="2026-01-01T00:00:00Z")
        self.item = dict(path="missing/sign.jpg", sha256="a" * 64, decision="approved",
                         eligible=True, readable=True, training_eligible=True)
        self.write(self.task / "config.json", {"target": "交通标牌"})

    def write(self, path, value):
        path.write_text(json.dumps(value), encoding="utf-8")

    def test_missing_and_io(self):
        self.assertEqual(load_inventory(self.root), [])
        self.assertFalse(self.root.exists())
        self.inventory.mkdir(parents=True)
        with self.assertRaises(OSError):
            load_inventory(self.root)

    def test_demo_and_quota(self):
        seed_demo(self.root)
        self.assertEqual((self.root / "demo.marker").read_bytes(), b"centers-demo-v1")
        rows = {r["id"]: r for r in load_inventory(self.root)}
        self.assertEqual(len(rows), 9)
        self.assertTrue(all(r["decision"] == "pending" for r in rows.values()))
        self.assertFalse(rows["sim-blocked"]["eligible"])
        self.assertFalse(rows["unreadable"]["readable"])
        self.assertEqual(rows["other-country"]["country"], "DE")
        self.assertNotEqual(rows["real-1"]["source_id"], rows["real-copy"]["source_id"])
        self.assertEqual(rows["real-1"]["image_sha256"], rows["real-copy"]["image_sha256"])
        req = Requirement("p", "d", "1", "l", "RO", "交通标牌", "前视", 4, 75, 25,
                          "a", "json", "o", "2026-01-01")
        for withdrawn, expected in [(None, (3, 1, 0, 0)), ("real-2", (2, 1, 1, 1))]:
            candidates = []
            for key in ("real-1", "real-2", "real-3", "real-copy", "sim-1", "sim-2"):
                data = {f.name: rows[key][f.name] for f in fields(Candidate)}
                data["decision"] = "withdrawn" if key == withdrawn else "approved"
                candidates.append(Candidate(**data))
            q = freeze(req, candidates).quota
            self.assertEqual((q.real, q.synthetic, q.gap, q.real_needed), expected)

    def test_no_overwrite_or_false_marker(self):
        self.root.mkdir()
        self.inventory.write_bytes(b"original")
        self.write(self.task / "rows.json", [self.item])
        with self.assertRaises(FileExistsError):
            seed_demo(self.root)
        with self.assertRaises(FileExistsError):
            import_frame_screen(self.root, self.task, **self.context)
        self.assertEqual(self.inventory.read_bytes(), b"original")
        self.assertFalse((self.root / "demo.marker").exists())

    def test_invalid_inventory(self):
        seed_demo(self.root)
        row = load_inventory(self.root)[0]
        for value in ({}, [None], [{}], [row, row], [dict(row, id="../")],
                      [dict(row, eligible=1)], [dict(row, frame=True)], [dict(row, origin="x")],
                      [dict(row, decision="yes")], [dict(row, decision="approved", readable=False)],
                      [dict(row, image_sha256="x")], [dict(row, name=" ")]):
            self.write(self.inventory, value)
            with self.assertRaises(ValueError):
                load_inventory(self.root)
        for raw in (b"[", b"\xff", b'[{"id":1,"id":2}]'):
            self.inventory.write_bytes(raw)
            with self.assertRaises(ValueError):
                load_inventory(self.root)

    def test_metadata_only(self):
        (self.task / "approved.json").write_bytes(b"invalid")
        self.write(self.task / "rows.json", [self.item])
        import_frame_screen(self.root, self.task, **self.context)
        row, = load_inventory(self.root)
        self.assertEqual((row["task_id"], row["name"]), ("task-123", "sign.jpg"))
        self.assertEqual(row["decision"], "pending")
        self.assertFalse(row["eligible"] or row["readable"])
        self.assertNotIn("training_eligible", row)
        self.assertFalse((self.root / "demo.marker").exists())
        other = self.base / "other"
        import_frame_screen(other, self.task, **self.context)
        self.assertEqual(load_inventory(other), [row])

    def test_reject_whole_snapshot(self):
        with self.assertRaises(FileNotFoundError):
            import_frame_screen(self.root, self.task, **self.context)
        for changes in ({}, {"country": "DE"}, {"path": "movie.mp4"}, {"sha256": None},
                        {"image_sha256": "b" * 64}, {"sha256": "b" * 64, "target_id": "x"}):
            self.write(self.task / "rows.json", [self.item, dict(self.item, **changes)])
            with self.assertRaises(ValueError):
                import_frame_screen(self.root, self.task, **self.context)
            self.assertFalse(self.root.exists())
        self.write(self.task / "rows.json", [self.item])
        with self.assertRaises(ValueError):
            import_frame_screen(self.root, self.task)
