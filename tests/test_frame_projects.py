import contextlib
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import frame_screen as fs


class ProjectTests(unittest.TestCase):
    def test_warehouse_reads_approval_without_promoting_labels(self):
        for key, trial in [("a", False), ("b", True)]:
            d = fs.job(key * 32)
            d.mkdir()
            fs.dump(
                d / "config.json",
                dict(mode="object", labels=["减速带"], validation_only=trial),
            )
            fs.dump(
                d / "rows.json",
                [dict(path=f"{i}.png", sha256=str(i)) for i in range(4)],
            )
            fs.dump(d / "approved.json", ["1", "3"])
        result = fs.delivery_frames(limit=1)
        self.assertEqual([t["id"] for t in result["tasks"]], ["a" * 32])
        self.assertEqual(result["items"], [dict(path="1.png", id="1")])
        self.assertEqual(
            fs.delivery_frames(result["task"], result["next"])["items"][0]["id"], "3"
        )
        fs.dump(fs.job("a" * 32) / "approved.json", ["3"])
        self.assertEqual(fs.delivery_frames()["tasks"][0]["count"], 1)
        self.assertFalse((self.root / "frame-tags.sqlite3").exists())

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.a, self.b = [self.root / k for k in ["a", "b"]]
        for p in (self.a, self.b):
            p.mkdir()
            Image.new("RGB", (64, 64)).save(p / "same.png")
        patches = contextlib.ExitStack()
        self.addCleanup(patches.close)
        if sys.platform=="win32":
            # Linux flock permits renaming a directory while its lock is open.
            patches.enter_context(patch("screen_project_removal._lock"))
        patches.enter_context(patch.object(fs, "ROOT", self.root))
        patches.enter_context(
            patch.object(fs, "source_dir", side_effect=lambda x: Path(x).resolve())
        )
        patches.enter_context(
            patch.dict(sys.modules, {"fcntl": Mock(LOCK_EX=2,LOCK_NB=4,LOCK_SH=1), "mining_bridge": Mock()})
        )

    def test_project_snapshot_and_removal(self):
        p = fs.command(dict(action="new_project", name="day", directory=str(self.a)))
        gid = p["id"]
        directories = [str(self.a), str(self.b)]
        updated = fs.command(
            dict(
                action="update_project",
                group=gid,
                name="night",
                directories=directories + [str(self.a)],
            )
        )
        self.assertEqual(updated["directories"], directories)
        with patch.object(fs, "start"):
            job = fs.command(
                dict(
                    action="search",
                    group=gid,
                    mode="object",
                    labels=["减速带"],
                    incremental=True,
                )
            )
        self.assertEqual(job["config"]["directories"], directories)
        self.assertTrue(job["config"]["incremental"])
        job["state"] = "empty"
        fs.dump(fs.job(job["id"]) / "status.json", job)
        with self.assertRaises(ValueError):
            fs.command(dict(action="delete_project",group=gid))
        plan=fs.command(dict(action="preview_delete_project",group=gid))
        self.assertEqual(plan["count"],1)
        fs.command(dict(action="delete_project",group=gid,confirmation=plan["confirmation"]))
        handler = Mock()
        fs.endpoint(handler, {"group": ["legacy"]})
        response = handler._send.call_args.args[1]
        self.assertEqual(response["projects"],[])
        self.assertEqual(response["jobs"],[])
        self.assertFalse(fs.job(job["id"]).exists())
        self.assertTrue((self.a / "same.png").exists())
        for action in ("delete_project", "search"):
            with self.assertRaises(ValueError):
                fs.command(dict(action=action, group=gid))
        with self.assertRaises(ValueError):
            fs.command(dict(action="delete_project", group="legacy"))

    def test_delete_rechecks_members_and_reuses_only_matching_source(self):
        key=fs.command(dict(action="new_project",name="a",directory=str(self.a)))["id"]
        def plan():
            r=fs.command(dict(action="preview_delete_project",group=key))
            return dict(action="delete_project",group=key,confirmation=r["confirmation"])
        def job(name,owner,mode):
            d=fs.job(name*32)
            d.mkdir()
            cfg=dict(group=owner,mode=mode)
            fs.dump(d/"config.json",cfg)
            fs.dump(d/"status.json",dict(id=d.name,state="review",config=cfg))
            return d
        original=job("a",key,"object")
        other=job("b","unrelated","image")
        stale=plan()
        image=job("c",key,"image")
        with self.assertRaises(ValueError):fs.command(stale)
        active=fs.load(image/"status.json")
        fs.dump(image/"status.json",dict(active,state="running"))
        with self.assertRaises(ValueError):fs.command(plan())
        fs.dump(image/"status.json",active)
        request=plan()
        with patch.object(fs,"dump",side_effect=OSError("test")):
            with self.assertRaises(OSError):fs.command(request)
        self.assertTrue(original.exists() and image.exists())
        cache=self.root/"scan-history.sqlite3"
        cache.write_bytes(b"unchanged")
        fs.command(request)
        self.assertFalse(original.exists() or image.exists())
        self.assertTrue(other.exists())
        self.assertEqual(cache.read_bytes(),b"unchanged")
        self.assertNotEqual(fs.command(dict(action="new_project",name="b",directory=str(self.b)))["id"],key)
        self.assertEqual(fs.command(dict(action="new_project",name="a-new",directory=str(self.a)))["id"],key)
        with self.assertRaises(ValueError):fs.command(request)

    def test_directory_selection_per_root(self):
        (self.a / "2M").mkdir()
        (self.a / "same.png").rename(self.a / "2M" / "same.png")
        empty = self.root / "empty"
        empty.mkdir()
        cfg = dict(directories=list(map(str, [empty, self.a, self.b])))
        self.assertEqual(
            list(fs.inputs(cfg)),
            [str(self.a / "2M" / "same.png"), str(self.b / "same.png")],
        )
        self.assertEqual(cfg["source_files"], 2)
        self.assertEqual(len(cfg["sources"]), 3)
        self.assertEqual(len(list(fs.inputs(dict(cfg, stride=10)))), 2)
        self.assertNotEqual(
            fs.frame_tags.project(dict(cfg, group="multi", directory=str(self.a))),
            str(self.a),
        )
        with self.assertRaises(ValueError):
            fs.directory_roots(dict(directories=[str(self.a), str(self.a / "2M")]))

    def test_incremental_screen(self):
        engine = Mock()
        engine.match.side_effect = lambda images: [[] for im in images]

        def scan(incremental, **changes):
            cfg = dict(
                group="123",
                directory=str(self.a),
                directories=[str(self.a), str(self.b)],
                limit=0,
                stride=1,
                mode="object",
                labels=["减速带"],
                reuse_tags=False,
                confidence=0.4,
                incremental=incremental,
            )
            cfg.update(changes)
            state = dict(scanned=0, unreadable=0, duplicates=0)
            with patch.object(fs, "Matcher", return_value=engine):
                fs.screen(self.root, cfg, state)
            return state

        self.assertEqual(scan(False, directories=[str(self.a)])["scanned"], 1)
        added = scan(True)
        self.assertEqual((added["scanned"], added["skipped_unchanged"]), (1, 1))
        self.assertEqual(scan(False)["scanned"], 2)
        engine.reset_mock()
        self.assertEqual(scan(True)["finish_reason"], "unchanged")
        engine.match.assert_not_called()
        (self.a / "new.png").write_bytes(b"bad")
        Image.new("RGB", (123, 89)).save(self.b / "same.png")
        self.assertEqual(scan(True)["unreadable"], 1)
        with self.assertRaises(ValueError):
            scan(True)
        Image.new("RGB", (64, 64)).save(self.a / "new.png")
        self.assertEqual(scan(True)["scanned"], 1)
        self.assertEqual(scan(True, confidence=0.5)["scanned"], 3)
        self.assertEqual(scan(False)["scanned"], 3)

    def test_unconsumed_or_rolled_back_frames_are_retried(self):
        db = self.root / "test.db"

        def history():
            conn = sqlite3.connect(db)
            self.addCleanup(conn.close)
            return fs.ScanHistory(conn, dict(group="123", incremental=True), {})

        files = [self.a / "same.png", self.b / "same.png"]
        first = history()
        self.assertEqual(list(first.filter(files, self.root / "stop")), files)
        first.consumed(True)
        first.publish()
        second = history()
        self.assertEqual(list(second.filter(files, self.root / "stop")), files[1:])
        second.consumed(True)
        second.db.close()
        self.assertEqual(list(history().filter(files, self.root / "stop")), files[1:])
