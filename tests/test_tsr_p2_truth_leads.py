import unittest
from pathlib import PurePosixPath

from tools import tsr_p2_truth_leads as audit


class LeadsTest(unittest.TestCase):
    def setUp(self):
        self.path = "/a/cam_front/1_1700000000123_2_3.jpg"
        self.frames = [dict(frame_id="a", camera="cam_front")]
        self.task = dict(self.frames[0], path_sha256=audit.digest(self.path.encode()),
                         timestamp_ms=1700000000123, source_job=audit.JOB)

    def test_binding(self):
        target = audit.cohort(self.frames, [self.task], [self.path], 1)
        self.assertEqual(target[1700000000123], ("a", PurePosixPath(self.path)))
        for field in self.task:
            with self.subTest(field=field), self.assertRaises((ValueError, KeyError)):
                audit.cohort(self.frames, [dict(self.task, **{field: "bad"})], [self.path], 1)

    def test_aliases(self):
        target = audit.cohort(self.frames, [self.task], [self.path], 1)
        for alias in ("1700000000.123", "1700000000123000", "1700000000_123"):
            rows = [("", "cam_front/renamed_" + alias + "_x.txt")] * 2
            result = audit.compare(target, rows)
            self.assertEqual(result["frames"], dict(id=0, stem=0, ms=1, second=1, ms_camera=1))

    def test_weak_hits(self):
        target = audit.cohort(self.frames, [self.task], [self.path], 1)
        rows = [("a", "1700000000.124.txt"), ("", "cam_other/1700000000.txt")]
        self.assertEqual(audit.compare(target, rows)["frames"],
                         dict(id=1, stem=0, ms=0, second=1, ms_camera=0))

    def test_fixed_depth(self):
        import tempfile
        from collections import Counter
        from pathlib import Path

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            group = root / "20260101_overseas_tsr-DE_1/annotation_txt/DE/img_txt_1/day/group"
            group.mkdir(parents=True)
            (group / "alias.txt").touch()
            (group / "other.jpg").touch()
            (group / "nested").mkdir()
            (group / "nested/ignored.txt").touch()
            stats = Counter()
            self.assertEqual(len(list(audit.annotations(root, stats))), 1)
            self.assertEqual(stats["hyphen"], 1)
