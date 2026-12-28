"""Offline tests. Never import server.py: its startup performs process recovery."""
import ast
import json
import os
import textwrap
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from dashboard import clip_task_api as api
from tools import tsr_stop


def handlers():
    path = Path(__file__).resolve().parents[1] / "dashboard/server.py"
    tree = ast.parse(path.read_text(encoding="utf8"))
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                 and n.name in ("stop_request", "kill_job")]
    scope = dict(os=Mock(name="fake_os"), JOBS_LOCK=threading.Lock(), JOBS={}, JOB_PROCS={})
    exec(compile(tree, str(path), "exec"), scope)
    return scope


def progress_handler():
    # Execute only the real GET branch against temporary fixtures.
    path = Path(__file__).resolve().parents[1] / "dashboard/server.py"
    source = path.read_text(encoding="utf8")
    start = source.index('        if u.path == "/api/tsr/walk_progress":')
    end = source.index('        if u.path == "/api/tsr/prescreen_progress":', start)
    scope = dict(os=os, json=json, TSR_OUT_DIR=api.TSR_BASE, normalize_net_path=str)
    exec("def get(self, u, q):\n" + textwrap.indent(textwrap.dedent(source[start:end]), "    "), scope)
    return scope["get"]


class StopTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.args = {}
        for p in (patch.object(api, "TSR_BASE", str(self.base)),
                  patch.object(api, "_runner_args", side_effect=self.args.get),
                  patch.dict(sys.modules, clip_task_api=api, signal=Mock())):
            p.start()
            self.addCleanup(p.stop)
        self.server = handlers()
        self.get = progress_handler()
        self.request = self.server["stop_request"]
        self.a = self.job(101)
        self.b = self.job(102)

    def job(self, pid):
        job = "FI_20261228_120000_%06x" % pid
        out = self.base / ("walk_" + job)
        out.mkdir()
        prog = self.base / (out.name + "_progress.json")
        prog.write_text(json.dumps(dict(phase="running", done=3)))
        (out / "task.json").write_text(json.dumps(dict(
            job=job, module="tsr", pid=pid, cooperative_stop=True)))
        config = out / "config.json"
        config.write_text(json.dumps(dict(out=str(out), progress=str(prog))))
        self.args[pid] = api.TSR_CMD + [str(config)]
        return out

    def stop(self):
        return self.request(dict(id=self.a.name[5:], module="TSR"))

    def progress(self, job):
        handler = Mock()
        handler._send.side_effect = lambda code, data: data
        return self.get(handler, Mock(path="/api/tsr/walk_progress"),
                        {"job": [job], "export": [str(self.base)]})

    def test_render_selected_and_export(self):
        for job, shared in (("20261228_120000", False), ("det_123_sim", False),
                            ("FI_export", True), ("FI_20261228_120000_abcdef", False)):
            folder = self.base / (job if shared else "walk_" + job)
            folder.mkdir()
            path = folder / ("progress.json" if shared else "walk_" + job + "_progress.json")
            for phase, alive in (("running", True), ("running", False),
                                 ("done", False), ("failed", False)):
                data = dict(phase=phase, alive=alive, done=33, total=40, ok=25)
                path.write_text(json.dumps(data))
                self.assertEqual(self.progress(job), data)
                self.assertEqual(self.request(dict(module="TSR", id=job))[0], 409)
            self.assertIsNone(tsr_stop.decision(folder))

    def test_unmanaged_root_progress(self):
        job = "FI_20261228_120000_abcdef"
        data = dict(phase="running", alive=True, done=44)
        (self.base / ("walk_" + job + "_progress.json")).write_text(json.dumps(data))
        self.assertEqual(self.progress(job), data)
        self.assertEqual(self.request(dict(module="TSR", id=job))[0], 409)
        data.update(phase="failed", error="legacy")
        api.walk_status(job, data)
        self.assertEqual(data, dict(phase="failed", error="legacy", alive=False, done=44))

    def test_two_tasks_and_repeat(self):
        job = self.a.name[5:]
        self.assertEqual(self.stop(), (202, {"ok": True, "accepted": True}))
        self.assertEqual(self.stop()[0], 202)
        self.assertEqual(self.progress(job), dict(phase="stopping", alive=True, done=3))
        states = {r["job"]: r["state"] for r in api.list_tsr_tasks()}
        self.assertEqual(states, {job: "stopping", self.b.name[5:]: "running"})
        with self.assertRaises(SystemExit):
            tsr_stop.checkpoint(self.a, publish=True)
        tsr_stop.checkpoint(self.b)
        self.assertIsNone(tsr_stop.decision(self.b))
        tsr_stop.mark_stopped(Path(str(self.a) + "_progress.json"))
        del self.args[101]
        self.assertEqual(self.stop()[0], 202)
        self.assertFalse(self.progress(job)["alive"])
        self.assertEqual(self.progress(job)["phase"], "stopped")
        states = {r["job"]: r["state"] for r in api.list_tsr_tasks()}
        self.assertEqual(states, {job: "stopped", self.b.name[5:]: "running"})
        tsr_stop.checkpoint(self.b, publish=True)

    def test_missing_runner_is_not_acknowledgement(self):
        self.assertEqual(self.stop()[0], 202)
        del self.args[101]
        job = self.a.name[5:]
        self.assertEqual(self.progress(job), dict(phase="stopping", alive=False, done=3))
        prog = Path(str(self.a) + "_progress.json")
        prog.write_text(json.dumps(dict(phase="failed", error="integrity")))
        self.assertEqual(self.progress(job), dict(phase="failed", alive=False, error="integrity"))
        self.assertEqual({r["job"]: r["state"] for r in api.list_tsr_tasks()}[job], "failed")

    def test_unowned(self):
        self.args[101] = self.args[102]
        self.assertEqual(self.stop()[0], 409)
        (self.a / "task.json").unlink()
        self.assertEqual(self.stop()[0], 409)
        for out in (self.a, self.b):
            self.assertIsNone(tsr_stop.decision(out))

    def test_invalid(self):
        for body in (None, {}, {"id": []}, {"id": "123", "pattern": ".*"},
                     {"id": "123", "module": "obj"}, {"id": "../x", "module": "TSR"}):
            self.assertGreaterEqual(self.request(body)[0], 400)

    def test_legacy_runner_and_terminal_phase(self):
        meta = self.a / "task.json"
        data = json.loads(meta.read_text())
        data.pop("cooperative_stop")
        meta.write_text(json.dumps(data))
        self.assertEqual(self.stop()[0], 409)
        job = self.a.name[5:]
        self.assertTrue(self.progress(job)["alive"])
        status = dict(phase="running", alive=False)
        api.walk_status(job, status)
        self.assertFalse(status["alive"])
        data["cooperative_stop"] = True
        meta.write_text(json.dumps(data))
        Path(str(self.a) + "_progress.json").write_text(json.dumps(dict(phase="done")))
        self.assertEqual(self.stop()[0], 409)
        self.assertIsNone(tsr_stop.decision(self.a))

    def test_publish_wins(self):
        tsr_stop.checkpoint(self.a, publish=True)
        self.assertEqual(self.stop()[0], 409)

    def test_waiting_and_restart(self):
        prog = Path(str(self.a) + "_progress.json")
        prog.write_text(json.dumps(dict(phase="queued", done=3)))
        def busy(_):
            self.assertEqual(self.stop()[0], 202)
            raise BlockingIOError
        acquire = Mock(side_effect=busy)
        with patch.object(tsr_stop.time, "sleep"):
            for _ in range(2):
                with self.assertRaises(SystemExit):
                    tsr_stop.wait_for_slot(None, self.a, acquire)
        acquire.assert_called_once()
        tsr_stop.mark_stopped(prog)
        data = json.loads(prog.read_text())
        self.assertEqual((data["phase"], data["done"]), ("stopped", 3))

    def test_legacy(self):
        os_mock = self.server["os"]
        os_mock.name = "posix"
        self.server["JOBS"]["x"] = dict(id="x", pid=25, status="running")
        proc = Mock(pid=26)
        self.server["JOB_PROCS"]["x"] = proc
        self.assertFalse(self.request({"id": "x"})[1]["killed"])
        os_mock.pidfd_open.assert_not_called()
        proc.pid = 25
        proc.poll.return_value = 0
        self.assertFalse(self.request({"id": "x"})[1]["killed"])
        sig = sys.modules["signal"]
        sig.pidfd_send_signal.assert_not_called()
        proc.poll.return_value = None
        self.assertTrue(self.request({"id": "x"})[1]["killed"])
        self.assertFalse(self.request({"id": "x"})[1]["killed"])
        sig.pidfd_send_signal.assert_called_once_with(os_mock.pidfd_open.return_value, sig.SIGTERM)
