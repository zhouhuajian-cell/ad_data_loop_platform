"""Monotonic scan timing. Queue and initialization are not inference throughput."""
from collections import deque
import time


class ScanTiming:
    def __init__(self, start, prior=None):
        prior = prior or {}
        self.previous = prior.get("scan_seconds", 0)
        self.elapsed = prior.get("elapsed_seconds", 0)
        self.start = start
        self.samples = deque([(start, prior.get("scanned", 0))])
        self.wall_start = time.time()

    def update(self, status, now):
        count = status["scanned"]
        elapsed = max(0.001, now - self.start)
        self.samples.append((now, count))
        while len(self.samples) > 2 and self.samples[1][0] <= now - 30:
            self.samples.popleft()
        t, n = self.samples[0]
        init = max(0, self.wall_start - status.get("started_at", self.wall_start))
        status.update(
            fps=round(count / (self.previous + elapsed), 2),
            recent_fps=round((count - n) / max(0.001, now - t), 2),
            scan_seconds=round(self.previous + elapsed, 2),
            elapsed_seconds=round(self.elapsed + init + elapsed, 2),
        )
