import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from screen_timing import ScanTiming


class TimingTest(unittest.TestCase):
    def test_excludes_queue_and_tracks_recent_rate(self):
        timer = ScanTiming(100)
        status = dict(scanned=100, started_at=timer.wall_start - 5, queue_seconds=900)
        timer.update(status, 110)
        self.assertEqual(status["elapsed_seconds"], 15)
        self.assertEqual(status["fps"], 10)
        status["scanned"] = 160
        timer.update(status, 140)
        self.assertEqual(status["fps"], 4)
        self.assertEqual(status["recent_fps"], 2)
        self.assertEqual(status["elapsed_seconds"], 45)
