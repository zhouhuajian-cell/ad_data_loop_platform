import hashlib
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools import tsr_qc3_cpu as q


class TestClient(unittest.TestCase):
    def test_lazy_failure_and_close(self):
        with patch.object(q.subprocess, "Popen", side_effect=OSError) as spawn:
            client = q.Client()
            spawn.assert_not_called()
            with tempfile.TemporaryDirectory() as tmp, patch.object(
                    q.tempfile, "TemporaryDirectory", return_value=Mock(name=tmp)):
                self.assertTrue(client.check("a", "b", [1]*4)["unavailable"])
            self.assertTrue(client.check("a", "b", [1]*4)["unavailable"])
            spawn.assert_called_once()
        client = q.Client()
        proc = client._proc = Mock()
        proc.wait.side_effect = subprocess.TimeoutExpired("worker", 1)
        with patch.object(os, "killpg", create=True), patch.object(os, "write", return_value=1):
            self.assertTrue(client.check("a", "b", [1]*4)["unavailable"])
        client.close()
        proc.kill.assert_called_once()
        proc.wait.assert_called_once_with(timeout=1)

    def test_protocol_and_reuse(self):
        # Exercise actual pipes and native stdout noise without production imports.
        script = """
import os
from tools import tsr_qc3_cpu as q
q._isolate = lambda: None
def load():
    os.write(1, b'noise')
    return None
q._load = load
class Fake:
    def __init__(self, net):
        self.count = 0
    def check(self, path, digest, box):
        self.count += 1
        if digest == 'bad':
            raise ValueError()
        return dict(q._empty(False), count=self.count)
q._Detector = Fake
q._serve()
"""
        client = q.Client()
        def start():
            proc = client._proc = subprocess.Popen(
                [sys.executable, "-B", "-c", script], cwd=Path(q.__file__).parents[1],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                start_new_session=os.name == "posix")
            q.threading.Thread(target=q._read, args=(proc.stdout, client._replies),
                               daemon=True).start()
        client._start = start
        try:
            self.assertEqual(client.check("a", "ok", [])["count"], 1)
            self.assertTrue(client.check("a", "bad", [])["unavailable"])
            self.assertEqual(client.check("a", "ok", [])["count"], 3)
            with patch.object(client._replies, "get", side_effect=queue.Empty):
                self.assertTrue(client.check("a", "ok", [])["unavailable"])
            self.assertIsNone(client._proc)
        finally:
            client.close()

    def test_load_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            weight = Path(tmp, "test.pt")
            weight.write_bytes(b"test")
            with patch.object(q, "WEIGHT", weight), patch.object(Path, "write_bytes") as write:
                with self.assertRaises(ValueError):
                    q._load()
                write.assert_not_called()
                with patch.object(q, "SHA", hashlib.sha256(b"test").hexdigest()), patch.dict(
                        sys.modules, {"torch": Mock(), "cv2": Mock(), "ultralytics": Mock()}):
                    net = sys.modules["ultralytics"].YOLO.return_value
                    net.task, net.names = "detect", {}
                    with self.assertRaises(ValueError):
                        q._load()
                    net.names = dict(enumerate(q.NAMES))
                    self.assertIs(q._load(), net)
        env = q._environment("tmp")
        self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "-1")
        self.assertEqual(env["YOLO_CONFIG_DIR"], "tmp")
        self.assertEqual(env["YOLO_AUTOINSTALL"], "false")


class TestDetector(unittest.TestCase):
    def setUp(self):
        import cv2
        import numpy as np
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name, "synthetic.jpg")
        image = np.full((400, 500, 3), (12, 100, 230), dtype=np.uint8)
        data = cv2.imencode(".jpg", image)[1].tobytes()
        self.path.write_bytes(data)
        self.digest = hashlib.sha256(data).hexdigest()
        self.box = [100, 100, 200, 200]
        self.net = Mock()
        self.detector = q._Detector(self.net)

    def results(self, *rows):
        data = Mock()
        data.cpu.return_value.tolist.return_value = list(rows)
        return [SimpleNamespace(boxes=SimpleNamespace(data=data))]

    def check(self):
        return self.detector.check(self.path, self.digest, self.box)

    def test_crop(self):
        coords = [v * 320 / 170 for v in (35, 35, 135, 135)]
        self.net.predict.return_value = self.results(coords + [.75, 0])
        result = self.check()
        self.assertEqual(result, dict(matched=True, unavailable=False, confidence=.75,
                                      iou=1., class_id=0, mode="crop"))
        image = self.net.predict.call_args.args[0]
        self.assertEqual(image.shape, (320, 320, 3))
        self.assertLess(image[0, 0, 0], image[0, 0, 2])
        opts = self.net.predict.call_args.kwargs
        self.assertEqual((opts["device"], opts["imgsz"], opts["iou"]), ("cpu", 960, .7))
        self.net.predict.assert_called_once()

    def test_full_cache_and_integrity(self):
        self.net.predict.side_effect = [
            self.results(), self.results(self.box + [.8, 1], [100,100,150,200,.9,6],
                                         [100,100,149,200,.99,3]), self.results(),
            self.results(), self.results(self.box + [.74999, 0])]
        for _ in range(2):
            self.assertEqual(self.check(), dict(matched=True, unavailable=False, confidence=.9,
                                                iou=.5, class_id=6, mode="full"))
        self.assertEqual(self.net.predict.call_count, 3)
        self.assertEqual(self.net.predict.call_args_list[1].kwargs["imgsz"], 1280)
        data = self.path.read_bytes() + b"x"
        self.path.write_bytes(data)
        with self.assertRaises(ValueError):
            self.check()
        self.digest = hashlib.sha256(data).hexdigest()
        self.assertEqual(self.check(), q._empty(False))

    def test_invalid(self):
        self.net.predict.return_value = self.results(self.box + [.9, 7])
        with self.assertRaises(ValueError):
            self.check()
        self.path.write_bytes(b"")
        self.digest = hashlib.sha256(b"").hexdigest()
        with self.assertRaises(Exception):
            self.check()


if __name__ == "__main__":
    unittest.main()
