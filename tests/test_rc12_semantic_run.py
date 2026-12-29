import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tools import rc12_semantic_run as run


class SemanticRunTest(unittest.TestCase):
    def test_blue_number_is_not_a_limit(self):
        crosswalk = run.read_review("c", dict(kind="crosswalk", value=None))
        for text in ("60", "90"):
            target = run.read_review("blue" + text, dict(kind="unknown", value=None))
            self.assertEqual(target["kind"], "unknown")
            self.assertEqual(target["visible_text"], text)
            self.assertEqual(target["unit"], "unknown")
            self.assertIsNone(target["value"])
            self.assertEqual(run.decision(crosswalk, target), ("conflict", "lost_crossing"))

    def test_reference_never_fills_in_a_missing_review(self):
        auto = dict(kind="speed_limit", value=100)
        missing = run.read_review(None, auto)
        self.assertEqual(missing["kind"], "unknown")
        self.assertIsNone(missing["value"])
        self.assertEqual(run.decision(missing, run.read_review("100", auto))[0], "uncertain")

    def test_same_function_changed_digits_and_disagreement(self):
        left = run.read_review("100", dict(kind="speed_limit", value=130))
        right = run.read_review("80", dict(kind="speed_limit", value=80))
        self.assertEqual(left["value"], 100)
        self.assertEqual(left["unit"], "unknown")
        self.assertFalse(left["automatic_agrees"])
        self.assertLess(left["confidence"], right["confidence"])
        self.assertEqual(run.decision(left, right)[0], "changed_value")
        self.assertEqual(run.decision(right, right)[0], "consistent")
        crosswalk = run.read_review("c", dict(kind="crosswalk", value=None))
        self.assertEqual(run.decision(crosswalk, right)[0], "conflict")

    def test_empty_blue_square_does_not_prove_crossing(self):
        self.assertEqual(run.inspect_crop(Image.new("RGB", (40, 40), "blue"))["kind"], "unknown")

    def test_digest_mismatch_rejected(self):
        with patch.object(run, "local", return_value=Path(__file__)):
            with self.assertRaisesRegex(ValueError, "Digest mismatch"):
                run.checked_bytes(Path(__file__), "0" * 64)

    def test_non_local_drive_rejected_before_io(self):
        with self.assertRaises(ValueError):
            run.local(Path("S:/data"))
