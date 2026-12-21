import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frame_screen as screen
import task_delete


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux worker locks")
class TestFrameDelete(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir="/tmp")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for p in (patch.object(screen, "ROOT", root), patch.object(task_delete, "_audit")):
            p.start()
            self.addCleanup(p.stop)
        self.key = "a" * 32
        self.d = screen.job(self.key)
        self.d.mkdir()
        self.state = dict(id=self.key, state="review", config=dict(mode="object"))
        screen.dump(self.d / "status.json", self.state)

    def test_preserve_sources_and_projects(self):
        for name in ("source.jpg", "projects.json"):
            (screen.ROOT / name).write_bytes(b"keep")
        screen.dump(self.d / "rows.json", [dict(path=str(screen.ROOT / "source.jpg"))])
        screen.dump(self.d / "approved.json", [])
        self.assertTrue(task_delete.delete_task(self.key)["ok"])
        self.assertFalse(self.d.exists())
        for name in ("source.jpg", "projects.json"):
            self.assertEqual((screen.ROOT / name).read_bytes(), b"keep")
        with self.assertRaises(ValueError):
            task_delete.delete_task(self.key)

    def test_active(self):
        for phase in ("running", "queued", "packing"):
            with patch.object(screen, "status", return_value=dict(self.state, state=phase)):
                with self.assertRaises(ValueError):
                    task_delete.delete_task(self.key)
            self.assertTrue((self.d / "status.json").exists())

    def test_download(self):
        import fcntl
        with (self.d / "review.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_SH)
            with self.assertRaises(ValueError):
                task_delete.delete_task(self.key)

    def test_unexpected_file(self):
        (self.d / "other.jpg").touch()
        with self.assertRaises(ValueError):
            task_delete.delete_task(self.key)
        self.assertTrue((self.d / "status.json").exists())

    def test_symlink(self):
        (self.d / "rows.json").symlink_to(self.d / "status.json")
        with self.assertRaises(ValueError):
            task_delete.delete_task(self.key)
