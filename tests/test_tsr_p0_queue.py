import hashlib
import multiprocessing
import os
import tempfile
import unittest
from unittest.mock import patch

from tools.tsr_p0_queue import Queue


def frame(i):
    fid = hashlib.sha256(str(i).encode()).hexdigest()
    return dict(frame_id=fid, sha256=fid, path=os.path.abspath(str(i)),
                width=100, height=100, country="RO", camera="front",
                timestamp_ms=i, source_job="synthetic", model="test", cut=0.5, targets=[])


def drain(path, barrier, job):
    q = Queue(path)
    try:
        first = q.claim(job, str(os.getpid()))
        barrier.wait(timeout=20)
        while first:
            result = dict(status="ok", attempts=[], frame_id=first["frame"]["frame_id"])
            if not q.finish(job, first["token"], result):
                raise RuntimeError("duplicate claim")
            first = q.claim(job, str(os.getpid()))
    finally:
        q.close()


class QueueTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "queue.db")
        self.q = Queue(self.path)
        self.addCleanup(self.q.close)

    def test_parallel_jobs(self):
        frames = list(map(frame, range(100)))
        for job in "ab":
            self.q.enqueue(job, frames)
        ctx = multiprocessing.get_context("spawn")
        barrier = ctx.Barrier(4)
        workers = [ctx.Process(target=drain, args=(self.path, barrier, j)) for j in "abab"]
        for p in workers:
            p.start()
        for p in workers:
            p.join(40)
            self.assertEqual(p.exitcode, 0)
        for j in "ab":
            self.assertEqual(self.q.stats(j), dict(done=100, pending=0, running=0, failed=0))
            self.assertEqual([r["frame_id"] for r in self.q.results(j)],
                             [f["frame_id"] for f in frames])

    @patch("tools.tsr_p0_queue.time.time")
    def test_restart(self, clock):
        clock.return_value = 100
        q = self.q
        for j in "ab":
            q.enqueue(j, [frame(1), frame(2)])
        t = q.claim("a", "old", 1)["token"]
        q.stop("a")
        self.assertTrue(q.renew("a", t, 5))
        self.assertFalse(q.finish("b", t, {}))
        q.close()
        q = Queue(self.path)
        self.addCleanup(q.close)
        clock.return_value = 102
        self.assertIsNone(q.claim("a", "new"))
        self.assertIsNotNone(q.claim("b", "new"))
        self.assertEqual(q.stats("a")["running"], 1)
        clock.return_value = 105
        self.assertEqual(q.stats("a")["pending"], 2)
        self.assertFalse(q.finish("a", t, {}))
        self.assertFalse(q.renew("a", t))
        self.assertFalse(q.fail("a", t, "late"))
        q.resume("a")
        new = q.claim("a", "new")
        self.assertEqual(new["frame"], frame(1))
        self.assertFalse(q.finish("a", t, {}))
        q.stop("a")
        self.assertTrue(q.finish("a", new["token"], {}))

    def test_batches_retries(self):
        q = self.q
        self.assertEqual(q.enqueue("a", list(map(frame, [0, 0, 1, 2])), 2), 3)
        with self.assertRaises(ValueError):
            q.enqueue("a", [frame(3), dict(frame(0), width=42)])
        items = [q.claim("a", "w") for _ in range(3)]
        self.assertEqual([i["batch_id"] for i in items], [1, 1, 2])
        for i in (2, 0):
            t = items[i]["token"]
            self.assertTrue(q.finish("a", t, {"i": i}))
            self.assertFalse(q.finish("a", t, {}))
        t = items[1]["token"]
        for i in range(3):
            if i:
                t = q.claim("a", "w")["token"]
            self.assertTrue(q.fail("a", t, str(i)))
            self.assertFalse(q.fail("a", t, "duplicate"))
        self.assertEqual(q.enqueue("a", list(map(frame, range(3)))), 0)
        self.assertIsNone(q.claim("a", "w"))
        a, b, c = q.results("a")
        self.assertEqual((a, c), ({"i": 0}, {"i": 2}))
        self.assertEqual([x["reason"] for x in b["attempts"]], ["0", "1", "2"])
        self.assertEqual(q.stats("a"), dict(done=2, failed=1, pending=0, running=0))
