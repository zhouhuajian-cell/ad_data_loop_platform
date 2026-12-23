"""Offline three-arm image evidence. Slopes in pixels are not metric branch angles."""

import numpy as np
import cv2


def arm_maps(tile):
    # For every possible contact, sample along ray normals on both sides of paint.
    ys, xs = np.mgrid[22:49:3, 32:79:3].reshape(2, -1)
    angles = np.deg2rad(np.arange(-80, 71, 5))
    offsets = np.arange(3, 32, 1, dtype="f")
    dx, dy = np.sin(angles), -np.cos(angles)
    x = xs[:, None, None] + dx[None, :, None] * offsets
    y = ys[:, None, None] + dy[None, :, None] * offsets

    def sample(x, y):
        return cv2.remap(
            tile,
            x.reshape(-1, len(offsets)).astype("f"),
            y.reshape(-1, len(offsets)).astype("f"),
            cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        ).reshape(x.shape)

    def rays(x, y):
        mid = sample(x, y)
        valid = (x >= 3) & (x <= 92) & (y >= 3) & (y <= 60)
        # Both flanks must be darker. Suppress curb edges and shadows.
        a, b = dy[None, :, None] * 3.5, dx[None, :, None] * 3.5
        strength = (mid - np.maximum(sample(x + a, y - b), sample(x - a, y + b))).clip(
            0, 80
        ) / 80
        return strength * valid

    return (
        xs,
        ys,
        angles,
        rays(x, y),
        rays(2 * xs[:, None, None] - x, 2 * ys[:, None, None] - y),
    )


def evidence(tile):
    tile = tile.astype("f")
    tile = (tile - np.median(tile)) * min(
        4, 140 / max(20, np.ptp(np.percentile(tile, [5, 98])))
    )
    xs, ys, angles, up, down = arm_maps(tile)
    parent = down[:, :, :14].mean(2)
    main = up[:, :, :19].mean(2)
    # A short internal gap followed by paint gives extra evidence of a dash.
    close = up[:, :, :12].max(2)
    far = up[:, :, 15:].max(2)
    blank = 1 - up[:, :, 10:17].mean(2)
    dashed = np.minimum(close, far) * blank
    # Increasing signed angular separation on the canonical left side.
    joint = main[:, :, None] * dashed[:, None, :]
    sep = angles[:, None] - angles[None, :]
    joint[:, (sep < 0.15) | (sep > 1.6)] = 0
    # The main can bend at the junction. Keep the two arms tied to one anchor.
    alignment = np.exp(-(((angles[:, None] - angles[None, :]) / 1.15) ** 2))
    cont = parent[:, None, :] * alignment
    joint *= cont.max(2)[:, :, None]
    i, m, d = np.unravel_index(joint.argmax(), joint.shape)
    p = cont[i, m].argmax()
    stats = [
        main[i, m],
        parent[i, p],
        dashed[i, d],
        close[i, d],
        far[i, d],
        blank[i, d],
        sep[m, d],
        abs(angles[m] - angles[p]),
        joint[i, m, d] ** (1 / 3),
    ]
    for line in [up[i, m], down[i, p], up[i, d]]:
        stats.extend(s.mean() for s in np.array_split(line, 6))
    return (
        (int(xs[i]), int(ys[i])),
        np.array(stats),
        [float(angles[j]) for j in (m, p, d)],
    )
