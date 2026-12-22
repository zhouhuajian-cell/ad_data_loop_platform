import socket, struct, sys, unittest
from pathlib import Path
from collections import Counter
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import perception_rpc as rpc
from perception_server import Scheduler, Engine


class Protocol(unittest.TestCase):
    def test_roundtrip(self):
        a, b = socket.socketpair()
        with a, b:
            parts = [
                np.empty((0, 6), np.float32),
                np.arange(24, dtype=np.uint8).reshape(2, 4, 3)[:, ::2],
            ]
            rpc.send(a, {"name": "锥桶"}, parts)
            info, got = rpc.receive(b)
            self.assertEqual(info, {"name": "锥桶"})
            for x, y in zip(parts, got):
                np.testing.assert_array_equal(x, y)

    def test_header(self):
        for size in (0, 1048577):
            a, b = socket.socketpair()
            with a, b, self.assertRaises(ValueError):
                a.sendall(struct.pack("!I", size))
                rpc.receive(b)

    def test_truncated(self):
        a, b = socket.socketpair()
        with a, b, self.assertRaises(ConnectionError):
            a.sendall(b"x")
            a.shutdown(socket.SHUT_WR)
            rpc.receive(b)

    def test_lru(self):
        e = Engine()
        for i in range(5):
            e.load(i, object)
        e.load(0, object)
        e.load(5, object)
        self.assertEqual(list(e.cache), [2, 3, 4, 0, 5])


class Queue(unittest.TestCase):
    def setUp(self):
        self.counts = Counter()
        self.calls = []
        from types import SimpleNamespace

        self.queue = Scheduler(SimpleNamespace(counts=self.counts, run=self.run_model))
        self.addCleanup(self.queue.close)

    def run_model(self, op, p, arrays):
        self.calls.append((p["prompt"], len(arrays)))
        return {}, arrays if p["prompt"] != "broken" else []

    def submit(self, name, i, w=1):
        return self.queue.submit(
            dict(op="detect", params=dict(prompt=name)), [np.full((1, w, 3), i, np.uint8)]
        )

    def test_batch(self):
        with self.queue.cv:
            a = self.submit("a", 1)
            b = self.submit("b", 2)
            c = self.submit("a", 3)
            d = self.submit("a", 4, 2)
            e = self.submit("b", 5)
            e.cancel()
        self.assertEqual([f.result(2)[1][0].flat[0] for f in (a, b, c, d)], [1, 2, 3, 4])
        self.assertEqual(self.calls, [("a", 2), ("b", 1), ("a", 1)])

    def test_failure_and_recovery(self):
        with self.assertRaisesRegex(RuntimeError, "incomplete"):
            self.submit("broken", 1).result(2)
        health = self.queue.submit(dict(op="health", params={}), []).result(2)
        self.assertEqual(health[0]["counts"]["errors"], 1)
        self.assertEqual(self.submit("a", 1).result(2)[1][0].flat[0], 1)

    def test_capacity(self):
        with self.queue.cv:
            items = [self.submit("a", i) for i in range(12)]
            with self.assertRaises(RuntimeError):
                self.submit("a", 12)
        for item in items:
            item.result(2)
        self.assertEqual(self.calls, [("a", 8), ("a", 4)])


class Replay(unittest.TestCase):
    def test_duplicates_reference_and_corruption(self):
        from perception_replay import score

        rows = [dict(sha256=h, cone=v) for h, v in zip("aabc", [1, 1, 0, 1])]
        output = [(h, ["cone"]) for h in "aabc"]
        counts = score(rows, output, ["cone"], {"c"})["micro"]
        self.assertEqual((counts["tp"], counts["P"], counts["R"]), (1, 0.5, 1))
        with self.assertRaises(ValueError):
            score(rows, output[::-1], ["cone"], set())
        with self.assertRaises(ValueError):
            score(rows, output[:-1], ["cone"], set())

    def test_no_evidence(self):
        from perception_replay import score

        empty = score([], [], ["cone"], set())["cone"]
        self.assertIsNone(empty["P"])
        self.assertIsNone(empty["R"])


class CheckGate(unittest.TestCase):
    def test_service_errors_block_qc(self):
        import os
        from unittest.mock import patch, Mock
        import auto_qc

        with patch.dict(os.environ, PERCEPTION_SOCKET="/missing"):
            for model in (None, Mock(side_effect=ConnectionError)):
                with patch.object(auto_qc, "_get_model", return_value=model):
                    passed, info = auto_qc.gate4_model_check(
                        np.zeros((128, 128, 3), np.uint8), (32, 32, 96, 96), "sign"
                    )
                    self.assertFalse(passed)
                    self.assertIn(info["model_check"], ("unavailable", "infer_failed"))
