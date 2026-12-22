"""Monotonic scan timing. Queue and initialization are not inference throughput."""
from collections import deque
import time


class ScanTiming:
    def __init__(self, start):
        self.start = start
        self.samples = deque([(start, 0)])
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
            fps=round(count / elapsed, 2),
            recent_fps=round((count - n) / max(0.001, now - t), 2),
            scan_seconds=round(elapsed, 2),
            elapsed_seconds=round(init + elapsed, 2),
        )
