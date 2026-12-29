"""Synthetic-only checks for the frozen RC11 split audit."""
from pathlib import Path
import tempfile
import unittest

from tools import rc11_split_audit as audit


def row(tag, **kw):
    return audit.key(dict(sha=tag * 64, **kw))


class SplitAuditTest(unittest.TestCase):
    def test_checked_reads_and_sha_reject_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / "rows.jsonl"
            p.write_bytes(b'{"x":1}\n{"x":2}\n')
            pin = audit.digest(p.read_bytes())
            self.assertEqual(list(audit.checked(p, pin, True)), [{"x": 1}, {"x": 2}])
            p.write_bytes(b'{"x":1}\n')
            with self.assertRaises(ValueError):
                audit.checked(p, pin, True)
        for v in (None, "z" * 64, "f" * 63):
            with self.assertRaises(ValueError):
                audit.sha(v)

    def test_source_render_aliases_and_blind_redaction(self):
        left = row("a", name="crop", image_sha="b" * 64)
        holdout = [row("c", source_sha="b" * 64), row("d", pixel_sha="e" * 64)]
        self.assertEqual(audit.conflicts([left, row("e")], audit.index(holdout)),
                         [{"name": "crop", "reasons": ["aliases"]},
                          {"name": "e" * 64, "reasons": ["aliases"]}])
        blind = audit.index([row("a")])
        self.assertEqual(audit.conflicts([left], blind), [{"name": "crop", "reasons": ["aliases"]}])
        self.assertEqual(audit.conflicts([row("c")], blind), [])
        alt = row("f", path="/build/train/" + "b" * 64 + ".jpg")
        self.assertEqual(audit.conflicts([alt], audit.index([left]))[0]["reasons"], ["aliases"])

    def test_case_slashes_route_and_repacked_paths(self):
        left = row("a", path=r"Set\RO\Clip\image.JPG", route=r"Set\RO\Clip")
        right = row("b", path="/x/v3-ro-20261226/raw/set/ro/clip/image.jpg", group="set/ro/clip")
        reasons = audit.conflicts([left], audit.index([right]))[0]["reasons"]
        self.assertEqual(reasons, ["paths", "group"])

    def test_clock_year_and_filename_fallback(self):
        self.assertIsNone(audit.timestamp({"stamp": 3456789123.123}))
        self.assertIsNone(audit.timestamp({"path": "1041728441.784.jpg"}))
        self.assertIsNone(audit.timestamp({"source": "/x/a_1789548680049_13.vin"}))
        self.assertIsNone(audit.timestamp({"path": "a" * 64 + ".jpg"}))
        self.assertEqual(audit.timestamp({"path": "1789548680.049.jpg"}), 1789548680.049)
        self.assertEqual(audit.timestamp({"source": "1_1789548680049_13.jpg"}), 1789548680.049)

    def test_exact_guard_and_missing_country(self):
        t = 1789548600
        idx = audit.index([row("a", country="RO", time=t)])
        on = row("b", country="RO", time=t + 120)
        off = row("c", country="RO", time=t - 120.001)
        other = row("d", country="CZ", time=t)
        unknown = row("e", country="RO")
        rows = [on, off, other, unknown]
        stats = audit.proximity(rows, idx)
        self.assertEqual((stats["comparable"], stats["unknown"], stats["within"]["120"]), (2, 2, 1))
        self.assertEqual(audit.close_names(rows, idx, 120), ["b" * 64])
        self.assertEqual(audit.conflicts(rows, idx), [{"name": "b" * 64, "reasons": ["near_country"]}])

    def test_video_alias_and_vehicle_protect_different_countries(self):
        vin = row("a", source="/mnt/logs_new/Car1/clip_002.vin", country="RO", time=1789548600)
        frame = row("b", source="/mnt/logs_new/car1/Clip_002/image.jpg", country="CZ", time=1789548601)
        other = row("c", source="/mnt/logs_new/Car1/clip_003.vin")
        self.assertEqual(audit.conflicts([frame], audit.index([vin]))[0]["reasons"],
                         ["clip", "recording", "near_vehicle"])
        self.assertEqual(audit.conflicts([other], audit.index([vin]))[0]["reasons"], ["recording"])
        linked = audit.linked_groups([vin, frame, other])
        self.assertEqual(len(set(linked.values())), 1)
        self.assertNotIn("clip", next(iter(linked.values())))
        self.assertEqual(audit.linked_groups([row("d")]), {})

    def test_all_planned_names_resolved_exclusively_to_train(self):
        train = [row("a", name="raw"), row("b", name="crop", source_sha="a" * 64)]
        plan = audit.schedule(train, [["raw", "crop"], ["raw"]])
        self.assertEqual(plan["steps"], [2, 1])
        self.assertEqual(plan["source_uses"], {3: 1})
        self.assertEqual(plan["row_uses"], {2: 1, 1: 1})
        for bad in ([["raw"]], [["raw", "crop", "val"]]):
            with self.assertRaises(ValueError):
                audit.schedule(train, bad)

    def test_profile_boxes_and_group_counts(self):
        a = row("a", country="RO", labels={"front": [[1, 1, 3, 4]]}, group="g")
        b = row("b", country="RO", labels={"front": []}, group="g")
        s = audit.profile([a, b], audit.index([a, b]))
        self.assertEqual(s["countries"]["RO"], {"rows": 2, "boxes": 1, "without_front": 1})
        self.assertEqual(s["distinct"]["group"], 1)
        self.assertEqual(s["known_time"], 0)


if __name__ == "__main__":
    unittest.main()
