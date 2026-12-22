"""Conservative frame-level drill-down without inventing stripe counts or connectivity."""

from pathlib import Path
import math

NAMES = {
    0: "白色实线",
    1: "白色虚线",
    2: "黄色实线",
    3: "黄色虚线",
    4: "人行横道线",
    5: "停止线",
    6: "纵向减速标线（鱼骨线）",
    7: "导流区边界",
    8: "分叉点候选",
    9: "汇入点候选",
    10: "虚实变化点候选",
}


def same_area(a, b):
    k, x, y, w, h, _ = a
    if k != b[0]:
        return False
    _, u, v, r, s, _ = b
    if k >= 8:
        return math.hypot(x + w * 0.5 - u - r * 0.5, y + h * 0.5 - v - s * 0.5) <= 3
    area = max(0, min(x + w, u + r) - max(x, u)) * max(0, min(y + h, v + s) - max(y, v))
    return area >= 0.45 * min(w * h, r * s) and max(w * h, r * s) <= 6 * min(
        w * h, r * s
    )


def adjacent(a, b):
    p, q = Path(a[0]), Path(b[0])
    if p.parent != q.parent or a[1] != b[1]:
        return False
    try:
        dt = float(q.stem) - float(p.stem)
    except ValueError:
        return False
    return 0.01 <= dt <= 0.25


def temporal_candidates(prev, cur, nxt):
    # Each record is path, shape, baseline components, ..., primary components.
    # Reject discontinuities and timestamps without a known timebase.
    if len(cur) < 4 or not adjacent(prev, cur) or not adjacent(cur, nxt):
        return
    h, w = cur[1]
    for a in cur[-1]:
        k, x, y, r, s, score = a
        if k not in NAMES or not all(
            any(same_area(a, b) for b in row[-1]) for row in (prev, nxt)
        ):
            continue
        if not any(same_area(a, b) for run in cur[2:-1] for b in run):
            continue
        if k in (4, 5) and r < 2 * s:
            continue
        if k == 6 and s < 5:
            continue
        hit = dict(
            label=NAMES[k],
            score=score,
            region=True,
            priority=False,
            weak_context=True,
            validated=False,
            verification="temporal-head-consensus",
            box=[
                int(x * w / 128),
                int((0.4 + y / 72) * h),
                int((x + r) * w / 128),
                int((0.4 + (y + s) / 72) * h),
            ],
        )
        if k >= 8:
            hit["point"] = [
                int((x + r * 0.5) * w / 128),
                int((0.4 + (y + s * 0.5) / 72) * h),
            ]
        yield hit
