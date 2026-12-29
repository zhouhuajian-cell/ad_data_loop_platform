"""Synthetic metadata only. No network, production imports, GPU, or database connections."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("inventory", ROOT / "tools/rc11_live_inventory.py")
inv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inv)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        # Keep temporary fixtures inside the verified local worktree.
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.loop = self.base / "loop"
        self.tmp = self.base / "tmp"
        self.frames = self.base / "frames"
        self.proc = self.base / "proc"
        for d in (self.loop / "jobs", self.loop / inv.VERSION, self.tmp, self.frames, self.proc):
            d.mkdir(parents=True)
        self.task = "012345abcd"
        self.frame = "e" * 32
        self.key = "f" * 64
        self.stem = "rc10m_" + self.task + "_000001"

    def job(self, **extra):
        rec = dict(stem=self.stem, task=self.task, model=inv.VERSION, sha=self.key,
                   country="RO", path="never-open-this-private-path", dets=["do-not-emit"])
        rec.update(extra)
        (self.loop / "jobs" / (self.stem + ".json")).write_text(json.dumps(rec))

    def frame_job(self, key, state, cfg, **extra):
        folder = self.frames / key
        folder.mkdir()
        status = dict(state=state, config=cfg, **extra)
        (folder / "status.json").write_text(json.dumps(status))
        return folder

    def cmdline(self, pid, *args):
        folder = self.proc / str(pid)
        folder.mkdir()
        (folder / "cmdline").write_bytes(b"\0".join(arg.encode() for arg in args) + b"\0")

    def test_manifest_includes_real_backups_and_staged_files(self):
        self.assertEqual(len(inv.PINS), 51)
        for digest in inv.PINS.values():
            self.assertRegex(digest, "^[0-9a-f]{64}$")
        for name in ("tools/render_selected.py", inv.UI + "index.html"):
            live = inv.PINS[inv.APP / name]
            self.assertEqual(live, inv.PINS[inv.QC3 / "stage" / name])
            self.assertNotEqual(live, inv.PINS[inv.QC3 / "before" / name])

    def test_storage_rejects_nested_mounts_but_ignores_unrelated_mounts(self):
        root = "1 0 259:2 / / rw - ext4 /dev/nvme0n1p2 rw"
        mount = "2 1 0:15 / {} rw - cifs remote ro"
        inv.storage_guard([root, mount.format("/mnt/logs_new"), mount.format("/tmp/other")])
        for path in ("/data", "/opt/ue5_synth/tools", "/tmp/prescreen_012345abcd.json",
                     "/data/avsynth/state/rc10m-loop/jobs", "/opt/ad_mining/tsr_sign.pt"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                inv.storage_guard([root, mount.format(path)])
        for lines in ([], [mount.format("/")]):
            with self.assertRaises(ValueError):
                inv.storage_guard(lines)

    def test_raw_hash_drift_missing_and_nonregular_files(self):
        p = self.base / "check"
        p.write_bytes(b"abc\r\n")
        expected = hashlib.sha256(b"abc\n").hexdigest()
        missing = self.base / "missing"
        result = inv.audit_files({p: expected, missing: expected, self.loop: expected})
        self.assertEqual(result["drift"], [str(p)])
        self.assertEqual(result["unreadable"], {str(missing): "FileNotFoundError", str(self.loop): "ValueError"})
        self.assertEqual(p.read_bytes(), b"abc\r\n")
        self.assertFalse(missing.exists())

    def test_history_is_aggregate_and_never_opens_source_or_cache(self):
        self.job()
        (self.loop / inv.VERSION / (self.key + ".json")).write_bytes(b"opaque-cache")
        for prefix in ("prescreen_", "prescreen_prog_"):
            (self.tmp / (prefix + self.task + ".json")).write_bytes(b"metadata-only")
        report = inv.history(self.loop, self.tmp)
        self.assertEqual(report["tmp_pairs"], {"both": 1})
        self.assertEqual(report["valid_jobs"], 1)
        self.assertEqual(report["missing_cache"], 0)
        for secret in (self.task, self.key, self.stem, "never-open", "do-not-emit"):
            self.assertNotIn(secret, json.dumps(report))
        self.assertEqual(inv.historical_changes(report), ["valid_jobs", "cache_files", "task_indexes"])

    def test_missing_cache_and_indexes_do_not_trigger_rebuild(self):
        self.job()
        report = inv.history(self.loop, self.tmp)
        self.assertEqual(report["missing_cache"], 1)
        self.assertEqual(report["tmp_pairs"], {"neither": 1})
        self.assertEqual(list(self.tmp.iterdir()), [])
        self.assertEqual(list((self.loop / inv.VERSION).iterdir()), [])

    def test_wrong_model_or_task_is_not_a_restorable_job(self):
        for fields in ({"model": "new"}, {"task": "other"}, {"stem": "wrong"}, {"sha": "not-a-digest"}):
            self.job(**fields)
            result = inv.history(self.loop, self.tmp)
            self.assertEqual((result["invalid_jobs"], result["tasks"]), (1, 0))

    def test_same_size_replacement_is_flagged(self):
        report = dict(valid_jobs=2093, cache_files=24836, jobs_sha256="changed", cache_names_sha256="changed",
                      tasks=7, tmp_pairs={"both": 3})
        self.assertEqual(inv.historical_changes(report), ["valid_jobs", "cache_files"])

    def test_queue_and_resume_are_distinct(self):
        d = self.frame_job(self.frame, "review", dict(tsr_route=inv.ROUTE), resumable=True)
        (d / "resume.sqlite3").write_bytes(b"opaque-never-open")
        self.frame_job("a" * 32, "queued", dict(detector=inv.VERSION))
        self.frame_job("b" * 32, "packing", dict(tsr_route={"policy": "legacy"}))
        self.frame_job("c" * 32, "running", dict(labels=["other"]))
        info, ids = inv.frame_status(self.frames)
        self.assertEqual((info["active"], info["resumable"], info["checkpoint_files"]), (2, 1, 1))
        self.assertEqual(info["states"], {"current_route/review": 1, "rc10m_replay/queued": 1,
                                          "other_tsr/packing": 1})
        self.assertNotIn(b"c" * 32, ids)
        self.assertNotIn(self.frame, json.dumps(info))

    def test_unrecognized_state_fails_closed(self):
        self.frame_job(self.frame, "unrecognized", dict(tsr_route=inv.ROUTE))
        with self.assertRaises(ValueError):
            inv.frame_status(self.frames)

    def test_visible_processes_are_exact_and_redacted(self):
        self.cmdline(1, "python", "/opt/tools/frame_screen.py", self.frame)
        self.cmdline(2, "python", "/opt/tools/frame_screen.py", "a" * 32)
        self.cmdline(3, "python", "/opt/tools/render_selected.py", "--out", "/private")
        self.cmdline(4, "python", "tsr_queued_runner.py")
        self.cmdline(5, "python", "rc11_train.py")
        self.cmdline(6, "python", "other_rc11_train.py")
        (self.proc / "7").mkdir()  # exited during enumeration
        info = inv.processes(self.proc, {self.frame.encode()})
        self.assertEqual(info, {"tsr_workers": {"frame_screen.py": 1, "render_selected.py": 1,
                                               "tsr_queued_runner.py": 1},
                                "rc11_processes": {"rc11_train.py": 1}})

    def test_activity_and_drift_have_distinct_exit_codes(self):
        history = dict(invalid_jobs=0, invalid_cache=0, missing_cache=0)
        files = dict(drift=[], unreadable={})
        frames = dict(active=0)
        pids = dict(tsr_workers={}, rc11_processes={})
        with patch.object(inv.sys, "platform", "linux"), patch.object(
                inv.Path, "read_text", return_value="1 0 259:2 / / rw - ext4 /dev/nvme0n1p2 rw"), \
                patch.object(inv, "audit_files", return_value=files), \
                patch.object(inv, "history", return_value=history), \
                patch.object(inv, "historical_changes", return_value=[]), \
                patch.object(inv, "frame_status", return_value=(frames, set())), \
                patch.object(inv, "processes", return_value=pids):
            self.assertEqual(inv.snapshot()[1], 0)
            frames["active"] = 1
            self.assertEqual(inv.snapshot()[1], 3)
            frames["active"] = 0
            pids["rc11_processes"] = {"rc11_train.py": 1}
            self.assertEqual(inv.snapshot()[1], 3)
            files["drift"] = ["tools/example.py"]
            self.assertEqual(inv.snapshot()[1], 2)

    def test_parent_link_is_rejected_before_read(self):
        real_stat = inv.Path.lstat

        def redirected(path):
            if path == self.loop:
                return inv.os.stat_result((0o120777,) + (0,) * 9)
            return real_stat(path)

        with patch.object(inv.Path, "lstat", redirected), patch.object(inv.os, "open") as opened:
            with self.assertRaises(ValueError):
                inv.fingerprint(self.loop / "anything")
            opened.assert_not_called()

    def test_failures_do_not_leak_input_names(self):
        with patch.object(inv.sys, "platform", "linux"), patch.object(
                inv.Path, "read_text", side_effect=PermissionError("private-input")):
            result, code = inv.snapshot()
        self.assertEqual(code, 2)
        self.assertEqual(result["incomplete"]["stage"], "storage")
        self.assertNotIn("private-input", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
