"""Conservative image checks for three rare classes after RC15 guarded classification.

Uses 64x64 BGR crops with 12% context. Abstentions retain the original localization.
"""
import numpy as np

CITY = 'E_SIGN_CITY_LIMIT'
BIKE = 'E_SIGN_BICYCLE_STREET_END'
WALK = 'E_SIGN_PEDESTRIAN_ZONE_END'
TARGETS = frozenset((CITY, BIKE, WALK))


def _sides(mask):
    # The padded face spans roughly [6,58). Allow skew and localization jitter.
    edges = [mask[11:53, 3:14], mask[11:53, 50:61],
             mask[3:14, 11:53].T, mask[50:61, 11:53].T]
    return np.array([np.any(s, axis=1).mean() for s in edges])


def _inset(gray):
    # A rectangular panel has a dark border inside a lighter lip.
    scale = max(20., float(np.median(gray[12:52, 12:52])))
    visible = []
    for a in (gray, gray[::-1], gray.T, gray.T[::-1]):
        line = a[2:15, 11:53]
        dark = line.min(axis=0)
        contrast = np.minimum(line[:4].max(0), line[-3:].max(0)) - dark
        visible.append(np.mean((line.argmin(0) >= 2) & (contrast > .10 * scale)))
    return np.array(visible)


def _slash(b, r):
    # Compare the cancellation diagonal to the two flanks inside the sign face.
    y, x = np.mgrid[:64, :64]
    inside = (x-31.5)**2 + (y-31.5)**2 < 24**2
    diagonal = np.abs(x+y-63)
    chroma = (r-b) / (r+b+1.)
    return chroma[inside & (diagonal < 8)].mean() - chroma[inside & (diagonal > 15)].mean()


def _supported(code, country, box, im):
    b, g, r = im.astype(np.float32).transpose(2, 0, 1)
    if code == CITY:
        # Reject color spill on one side of an otherwise plain supplementary sign.
        chroma = np.minimum(b - g, b - r)
        blue = chroma - np.median(chroma[13:51, 13:51]) > 8
        sides = _sides(blue)
        aspect = (box[2] - box[0]) / (box[3] - box[1])
        rim = _inset((b + g + r) / 3.)
        if country == 'AT':
            # Allow low chroma when a compact plate still has a distinct inset rim.
            return (np.count_nonzero(sides >= .40) >= 3 or sides.min() >= .20
                    or (aspect <= 2 and np.count_nonzero(rim >= .40) >= 3))
        if country == 'CZ':
            return aspect <= 3 and np.count_nonzero(rim >= .40) >= 3
        return True
    blue = np.mean((b > r + 12) & (b > g + 8))
    if code == BIKE and country == 'AT':
        # Do not apply this test to jurisdictions with monochrome bicycle zones.
        return blue >= .28 and _slash(b, r) >= .08
    if code == WALK and country == 'CZ' and blue >= .20:
        # Very low light can erase chroma. Abstain from overriding the existing route there.
        if np.percentile((b+g+r)/3., 95) >= 110:
            return _slash(b, r) >= .08
    return True


def refine(row, sc, style, labels, images):
    """Only downgrade unsupported weak classes to Other. Never change boxes or inputs."""
    boxes = row['boxes']
    if len(labels) != len(boxes) or len(images) != len(boxes):
        raise ValueError('crop/label/box count mismatch')
    out = list(labels)
    for i, (box, code) in enumerate(zip(boxes, labels)):
        if code not in TARGETS:
            continue
        if len(box) != 4 or not np.isfinite(box).all() or min(box[2]-box[0],box[3]-box[1]) <= 0:
            raise ValueError('invalid box')
        if min(box[2]-box[0],box[3]-box[1]) < 24:
            continue
        im = images[i]
        if not isinstance(im, np.ndarray) or im.shape != (64,64,3) or im.dtype != np.uint8:
            raise ValueError('expected 64x64 BGR uint8')
        if not _supported(code, row['country'], box, im):
            out[i] = 'Other'
    return out
