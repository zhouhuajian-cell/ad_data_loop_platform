import unittest
from dataclasses import FrozenInstanceError, replace

from dashboard.center_manifest import Candidate, Quota, Requirement, freeze


LINE = Requirement("project", "d1", "1", "l1", "RO", "sign", "front",
                   10000, 80, 20, "manual", "jpg", "owner", "2027-01-01")


def image(i, **changes):
    digest = f"{i:064x}"
    row = Candidate("source", str(i), f"/data/{i}.jpg", "front", "2026-01-01T12:00Z",
                    0, digest, digest, "RO", "real", "front", "sign", "box1",
                    "task1", "review1", "approved", True)
    return replace(row, **changes)


class ManifestTests(unittest.TestCase):
    def test_plan_example(self):
        rows = (image(i, origin="real" if i < 7600 else "synthetic") for i in range(8500))
        self.assertEqual(freeze(LINE, rows).quota, Quota(7600, 900, 1500, 400, 1100))

    def test_limits_and_rounding(self):
        rows = [image(i, origin="synthetic") for i in range(4)]
        line = replace(LINE, quantity=9, max_synthetic_pct=90)
        self.assertEqual(freeze(line, rows).quota, Quota(0, 1, 8, 8, 0))
        blocked = freeze(replace(line, max_synthetic_pct=0), rows)
        self.assertEqual(blocked.quota, Quota(0, 0, 9, 9, 0))
        self.assertEqual({reason for _, reason in blocked.excluded}, {"synthetic_limit"})
        full = freeze(replace(line, quantity=1), rows + [image(5), image(6)])
        self.assertEqual(full.quota, Quota(1, 0, 0, 0, 0))
        self.assertEqual(full.excluded[0][1], "quota_full")

    def test_identity(self):
        a = image(1)
        moved = replace(a, path="/elsewhere")
        changed = replace(a, asset_sha256="f" * 64)
        self.assertEqual(a.object_id, moved.object_id)
        self.assertEqual(a.asset_id, changed.asset_id)
        self.assertNotEqual(a.version_id, changed.version_id)
        for other in (changed, replace(a, frame=1), replace(a, camera="rear"),
                      replace(a, source_id="other")):
            self.assertNotEqual(a.frame_id, other.frame_id)
        conflict = freeze(LINE, [a, changed])
        self.assertEqual(conflict.included, ())
        self.assertEqual([r for _, r in conflict.excluded], ["version_conflict"] * 2)
        original = freeze(LINE, [a])
        self.assertNotEqual(original.manifest_id, freeze(LINE, [changed]).manifest_id)
        self.assertNotEqual(original.manifest_id, freeze(replace(LINE, revision="2"), [a]).manifest_id)

    def test_duplicates_and_order(self):
        a = image(1)
        box = replace(a, target_id="box2")
        self.assertEqual(box.frame_id, a.frame_id)
        self.assertNotEqual(box.object_id, a.object_id)
        rows = [a, box, a, replace(a, source_id="z"), replace(a, frame=2, image_sha256="b"*64)]
        result = freeze(LINE, rows)
        self.assertEqual(result.manifest_id, freeze(LINE, reversed(rows)).manifest_id)
        self.assertEqual(result.quota.real, 2)
        self.assertCountEqual([r for _, r in result.excluded],
                              ["duplicate_frame", "duplicate_frame", "duplicate_image"])

    def test_withdrawal(self):
        a = image(1)
        original = freeze(LINE, [a])
        revoked = replace(a, review_id="review2", decision="withdrawn")
        revised = freeze(LINE, [a, revoked], original)
        self.assertEqual(revised.previous_id, original.manifest_id)
        self.assertEqual(revised.withdrawn_ids, (a.object_id,))
        self.assertEqual(revised.quota.gap, 10000)
        self.assertEqual(original.quota.gap, 9999)
        self.assertIs(freeze(LINE, [revoked, a], revised), revised)
        with self.assertRaises(FrozenInstanceError):
            original.included[0].decision = "withdrawn"
        with self.assertRaises(ValueError):
            freeze(replace(LINE, line_id="other"), [], original)

    def test_exclusions(self):
        self.assertEqual(freeze(LINE, []).included, ())
        for changes, reason in [
            (dict(path=""), "missing_path"), (dict(readable=False), "unreadable"),
            (dict(country="DE"), "country_mismatch"), (dict(scene="night"), "scene_mismatch"),
            (dict(target="car"), "target_mismatch"), (dict(origin="?"), "invalid_origin"),
            (dict(asset_sha256=""), "invalid_digest"), (dict(decision="pending"), "unapproved"),
            (dict(decision="rejected"), "rejected")]:
            row = image(1, **changes)
            self.assertEqual(freeze(LINE, [row]).excluded, ((row, reason),))

    def test_invalid_input(self):
        for changes in (dict(quantity=True), dict(min_real_pct=-1),
                        dict(max_synthetic_pct=101), dict(unit="box"), dict(owner=" ")):
            with self.assertRaises(ValueError):
                replace(LINE, **changes)
        with self.assertRaises(ValueError):
            image(1, frame=-1)
