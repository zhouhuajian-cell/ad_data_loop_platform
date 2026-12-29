import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import mining_bridge, task_provenance
from tools.tsr_p0_manifest import make_frame, normalize_pool, freeze_pool


class ManifestTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "cam_st_x2f_front" / "25467_1789548641049_13_0.jpg"
        self.path.parent.mkdir()
        self.path.write_bytes(b"fixture")
        self.args = ("RO", "abcdefgh123", "v1", 0.4)
        self.hit = dict(box=[0, 1, 10, 10], score=0.7, source="detector")
        self.row = dict(path=str(self.path), width=10, height=10,
                        sha256=hashlib.sha256(b"fixture").hexdigest())
        self.pool = dict(pool_id="SK_OTHER_SIM_abcdefgh",
                         items=[dict(self.row, boxes=[self.hit])])

    def test_roundtrip(self):
        frames = normalize_pool(self.pool, *self.args)
        self.assertEqual(frames, [make_frame(dict(self.row, hits=[self.hit]), *self.args)])
        frame = frames[0]
        self.assertEqual((frame["camera"], frame["timestamp_ms"]),
                         ("cam_st_x2f_front", 1789548641049))
        target = frame["targets"][0]
        self.assertEqual((target["shape"], target["usable"]), ("unknown", False))
        self.assertRegex(target["target_id"], "^[a-f0-9]{64}$")
        path = freeze_pool(frames, self.root)
        self.assertEqual(path, freeze_pool(frames, self.root))
        with patch.object(mining_bridge, "POOLS_DIR", str(self.root)):
            raw, pool = task_provenance.load_pool_snapshot(path.stem, "TSR", "RO")
        self.assertEqual(raw, path.read_bytes())
        self.assertEqual(normalize_pool(pool, *self.args), frames)
        target.update(shape="circle", usable=True)
        self.assertNotEqual(path, freeze_pool(frames, self.root))
        self.assertEqual(raw, path.read_bytes())
        pool["frames"][0]["targets"].clear()
        self.assertRaises(ValueError, normalize_pool, pool, *self.args)

    def test_strict_and_collision(self):
        frames = normalize_pool(self.pool, *self.args)
        self.path.write_bytes(b"changed")
        self.assertRaises(ValueError, normalize_pool, self.pool, *self.args)
        self.assertRaises(ValueError, freeze_pool, frames, self.root)
        path = freeze_pool(frames, self.root, verify_files=False)
        path.write_bytes(b"existing")
        self.assertRaises(ValueError, freeze_pool, frames, self.root, False)
        self.assertEqual(path.read_bytes(), b"existing")
        frames[0]["targets"][0]["box"][0] = 1
        self.assertRaises(ValueError, freeze_pool, frames, self.root, False)

    def test_binding(self):
        self.assertRaises(ValueError, normalize_pool,
                          dict(self.pool, pool_id="SK_OTHER_SIM_other"), *self.args)
        keys = ("country", "source_job", "model", "cut")
        for key, value in zip(keys, ("BR", "other", "v2", 0.5)):
            self.assertRaises(ValueError, normalize_pool, dict(self.pool, **{key: value}), *self.args)
            args = list(self.args)
            args[keys.index(key)] = None
            self.assertRaises(ValueError, normalize_pool, self.pool, *args)

    def test_bad_rows(self):
        for fields in (dict(country="BR"), dict(camera="rear"), dict(path="relative.jpg"),
                       dict(sha256="A"*64), dict(timestamp_ms=0), dict(width=False),
                       dict(boxes=[self.hit]*2), dict(boxes=[dict(self.hit, score=float("nan"))])):
            item = dict(self.pool["items"][0], **fields)
            self.assertRaises(ValueError, normalize_pool, dict(self.pool, items=[item]), *self.args)
        for items in ([], self.pool["items"]*2):
            self.assertRaises(ValueError, normalize_pool, dict(self.pool, items=items), *self.args)

    def test_boxes(self):
        self.assertEqual(make_frame(dict(self.row, hits=[]), *self.args)["targets"], [])
        for box in ([1, 1, 1, 2], [-1, 0, 2, 2], [0, 0, 11, 1], [0.5, 0, 2, 2]):
            self.assertRaises(ValueError, make_frame,
                              dict(self.row, hits=[dict(self.hit, box=box)]), *self.args)
