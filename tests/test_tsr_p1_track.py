import hashlib
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from tools.tsr_p1_track import link


class Tracks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.sign = np.zeros((48, 48, 3), np.uint8)
        cv2.circle(self.sign, (24, 24), 21, (255, 255, 255), -1)
        cv2.putText(self.sign, "A", (12, 34), 0, .8, (0, 0, 0), 3)

    def frame(self, ms, xs=(40,), size=40, sign=None, usable=True):
        im = np.zeros((200, 800, 3), np.uint8)
        targets = []
        for i, x in enumerate(xs):
            im[80:80+size, x:x+size] = cv2.resize(
                self.sign if sign is None else sign, (size, size))
            targets.append(dict(target_id=(ms*10+i), box=[x, 80, x+size, 80+size],
                                score=.9, shape="circle", usable=usable))
        path = self.base / ("%s.png" % ms)
        raw = cv2.imencode(".png", im)[1].tobytes()
        path.write_bytes(raw)
        return dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest(),
                    camera="A", timestamp_ms=ms, frame_id=ms, width=800,
                    height=200, targets=targets)

    def test_bridge_and_rank(self):
        frames = [self.frame(0, size=26), self.frame(780, [92], 22, usable=False),
                  self.frame(2090, [160], 42)]
        out = link(frames)
        self.assertEqual([out[k]["rank"] for k in (0, 7800, 20900)], [2, 3, 1])
        self.assertEqual(out[0]["track_size"], 3)
        self.assertEqual(out, link(frames))

    def test_ambiguity_both_directions(self):
        for a, b in [([80], [50, 110]), ([50, 110], [80])]:
            out = link([self.frame(0, a), self.frame(1000, b)])
            self.assertEqual(len({m["track_id"] for m in out.values()}), 3)

    def test_separate(self):
        first = self.frame(0)
        for second in [self.frame(2200), self.frame(900, [300]),
                       self.frame(980, sign=255-self.sign)]:
            self.assertEqual(link([first, second])[0]["track_size"], 1)
        second = self.frame(1000, [60])
        for key, value in [("timestamp_ms", 0), ("camera", "B")]:
            self.assertEqual(link([first, dict(second, **{key: value})])[0]["track_size"], 1)
        sub = self.base / "other"
        sub.mkdir()
        new = sub / "frame.png"
        Path(second["path"]).rename(new)
        self.assertEqual(link([first, dict(second, path=new)])[0]["track_size"], 1)

    def test_limits_and_shape(self):
        frames = [self.frame(i*1000) for i in range(8)]
        out = link(frames)
        self.assertEqual(out[0]["track_size"], 7)
        self.assertEqual(out[70000]["track_size"], 1)
        frames[1]["targets"][0]["shape"] = None
        frames[2]["targets"][0]["shape"] = "triangle"
        self.assertEqual(link(frames[:3])[20000]["track_size"], 1)

    def test_integrity_and_suppression(self):
        one, skip, two = self.frame(0), self.frame(700, [55, 110]), self.frame(1500)
        Path(skip["path"]).unlink()
        out = link([one, skip, two], suppressed=[skip["sha256"]])
        self.assertEqual(set(out), {0, 15000})
        self.assertEqual(out[0]["track_size"], 1)
        for bad in [dict(one, sha256="a"*64), dict(one, width=1)]:
            with self.assertRaises(ValueError):
                link([bad])

    def test_visibility_and_focus(self):
        one = self.frame(0)
        two = self.frame(1000, [50])
        two["targets"].append(dict(target_id=10001, box=[50, 80, 60, 120],
                                   score=.8, shape="square", usable=False))
        blurred = self.frame(1500, sign=cv2.GaussianBlur(self.sign, (11, 11), 3))
        out = link([two, dict(one, timestamp_ms=2000)])
        self.assertEqual(out[0]["rank"], 1)
        self.assertEqual(out[10000]["rank"], 2)
        self.assertLess(link([blurred])[15000]["quality"], out[0]["quality"])

    def test_two_independent_matches(self):
        out = link([self.frame(0, [40, 400]), self.frame(900, [430, 65])])
        self.assertEqual(out[0]["track_id"], out[9001]["track_id"])
        self.assertEqual(out[1]["track_id"], out[9000]["track_id"])
        self.assertNotEqual(out[0]["track_id"], out[1]["track_id"])
