"""Offline synthetic tests. No images, model imports, subprocesses or shared files."""
from copy import deepcopy
from pathlib import Path
import unittest
from unittest.mock import patch

from tools import rc11_unused_panels as panels

split = panels.split
NOW = 1789880000.0


def sample(tag, recording="run_2M", chunk=1, when=NOW, country="RO", car="van", **fields):
    path = "/mnt/logs_new/%s/%s/20260919/%s_%03d/%s.jpg" % (car, country, recording, chunk, tag)
    raw = dict(country=country, time=when, source=path, sha=tag * 64, index=1,
               folder="20260919", day="20260919")
    raw.update(fields)
    return panels.road_key(raw)


def choose(candidates, past=(), hard=()):
    return panels.select(candidates, split.index(hard), split.index(past))


class UnusedPanelsTest(unittest.TestCase):
    def test_recording_exception_never_relaxes_a_hard_reference(self):
        old = sample("a", "road_2M", chunk=2, when=NOW - 400)
        target = sample("b", "road_2M", chunk=3)
        self.assertEqual(choose([target], hard=[old])[0], [])
        selected, stats = choose([target], past=[old])
        self.assertEqual(stats["no_reused_recording"], {})
        self.assertEqual(selected, [dict(country="RO", index=1, sha="b"*64,
                                         group=split.digest(b"road_2m"), min_gap_s=400)])
        self.assertEqual(choose([target], past=[old], hard=[old])[0], [])

    def test_same_clip_or_packet_or_pixels_or_path_always_blocks(self):
        target = sample("a", "new_2M", pixel="c" * 64, packet="d" * 64)
        for old in [sample("b", "new_2M", when=NOW-500),
                    sample("c", "other_2M", when=NOW-500),
                    sample("d", "other_2M", when=NOW-500),
                    sample("b", "other_2M", when=NOW-500, source_sha="a"*64),
                    sample("b", "other_2M", when=NOW-500,
                           source=r"/mnt/logs_new/van/RO/20260919/NEW_2M_001/A.jpg")]:
            self.assertEqual(choose([target], past=[old])[0], [])

    def test_guard_is_inclusive_by_country_and_vehicle_and_reports_nearest(self):
        target = sample("a", "target_2M")
        old = sample("b", "old_2M", country="SK", when=NOW-120)
        other = sample("c", "other_2M", car="second", when=NOW+120)
        for ref in (old, other):
            self.assertFalse(choose([target], past=[ref])[0])
        old["time"] -= 0.001
        other["time"] += 90
        selected, stats = choose([target], past=[old], hard=[other])
        self.assertAlmostEqual(selected[0]["min_gap_s"], 120.001)
        self.assertEqual(stats["over_121"], {})
        self.assertEqual(stats["no_reused_recording"], {"RO": 1})
        self.assertNotIn("/mnt/", panels.encode(selected).decode())

    def test_unknown_timing_and_protected_ro_day_are_never_selected(self):
        other = sample("a", "other_2M", when=NOW-400)
        for extra in (dict(day="20260916"), dict(folder="20260916"),
                      dict(source="/mnt/logs_new/van/RO/20260916/new_2M_003/b.jpg")):
            self.assertEqual(choose([sample("b", "new_2M", **extra)], hard=[other])[0], [])
        self.assertEqual(choose([sample("b", "new_2M")])[0], [])
        for extra in (dict(when=None), dict(when=0), dict(source="/mnt/logs_new/van/image_2M.jpg"),
                      dict(source="/mnt/logs_new/van/RO/20260919/day_8M_003/b.jpg")):
            with self.assertRaises(ValueError):
                sample("b", "new_2M", **extra)

    def test_unknown_candidates_cannot_become_ground_truth(self):
        with self.assertRaisesRegex(ValueError, "unapproved"):
            panels.verify(dict(schema=1, anchors=panels.ANCHORS, independent_truth=["prediction"]))

    def test_early_subset_uses_distinct_country_and_pool_contract(self):
        report = dict(pressure=[{"country": "RO", "index": -1}],
                      early_unreviewed=[dict(country=cc, index=0) for cc in panels.COUNTRIES])
        self.assertEqual(panels.shortlist(report), report["pressure"])
        self.assertEqual([r["country"] for r in panels.shortlist(report, True)], ["AT", "CZ", "RO", "SK"])

    def test_shortlist_integrity_rejects_duplicates_scores_and_reordering(self):
        rows = [dict(country="BR", index=i, sha=s*64, group="f"*64, min_gap_s=123.456)
                for i, s in enumerate(("a", "b"))]
        pin = split.digest(panels.encode(rows))
        panels.verify_list(rows, 2, pin)
        for change in (dict(sha="a"*64), dict(index=0), dict(score=1), dict(group="bad"), dict(min_gap_s=120)):
            modified = deepcopy(rows)
            modified[1].update(change)
            with self.assertRaises(ValueError):
                panels.verify_list(modified, 2, split.digest(panels.encode(modified)))
        with self.assertRaisesRegex(ValueError, "drift"):
            panels.verify_list(rows[::-1], 2, pin)

    def test_pinned_input_rejected_before_parsing_and_nonsource_paths_rejected(self):
        reader = panels.Reader()
        path = panels.BASE / "fixture.jsonl"
        raw = b'{"id":1}\n{"id":2}\n'
        with patch.object(panels, "metadata", return_value=raw):
            with self.assertRaisesRegex(ValueError, "changed"):
                reader(path, split.digest(raw[:-1]))
            self.assertEqual(list(reader(path, split.digest(raw))), [{"id": 1}, {"id": 2}])
        for other in (Path("/outside/source.json"), panels.BASE / "frame.jpg", panels.BASE / "data.pt"):
            with self.assertRaises(ValueError):
                panels.metadata(other)

    def test_unsafe_export_names_rejected_without_disk_writes(self):
        for name in ("../x.json", "a/b.json", r"S:\out.json", r"\\host\share\a.json",
                     "x.json:log", "NUL.json", "com1.json", "x.jpg"):
            with self.assertRaises(ValueError):
                panels.local_file(name)

    def test_remote_payload_is_standalone_and_excludes_blind_and_image_readers(self):
        source = panels.remote_source()
        compile(source, "<stdin>", "exec")
        for term in (b"def p1_rows", b"/data/tsr_p0_runs", b"suppress-samples", b"import torch",
                     b"from PIL", b"import cv2"):
            self.assertNotIn(term, source)


if __name__ == "__main__":
    unittest.main()
