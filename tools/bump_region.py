"""Check visual evidence for generic speed bump retrieval windows."""

VERSION = "bump-fusion-1.1-rc6"

PAINT = [
    "parallel rows of short white rectangular lane markings on a highway",
    "double dashed white speed reduction markings along a traffic lane",
    "a yellow crosshatched keep clear box painted on the road",
    "flat yellow transverse rumble stripes painted across the asphalt",
    "white diagonal chevrons painted in a lane divider",
    "a zebra crossing with flat white stripes on a city street",
]

ROAD_DISTRACTORS = [
    "a painted black and yellow barrier running alongside a highway",
    "a low black and yellow kerb along a pedestrian fence",
    "a white dashed lane divider on the road ahead of a dashcam",
    "flat double yellow lines on an asphalt road",
    "a black asphalt repair patch across a lane",
    "a yellow striped concrete traffic island at an intersection",
]


def lane_pattern(im, box, broad):
    """Opposing long yellow diagonals or repeated rows of paired white dashes."""
    import cv2
    import numpy as np

    if broad:
        rgb = np.asarray(im.crop(box).resize((480, 180)))
        r, g, b = cv2.split(rgb.astype(np.int16))
        yellow = ((r-b > 22) & (g-b > 13) & (r >= g-2) & (r > 75)).astype(np.uint8)
        lines = cv2.HoughLinesP(yellow, 1, np.pi/180, 38, minLineLength=68, maxLineGap=9)
        if lines is None:
            return False
        slopes = {int(np.sign(v-y)) for x,y,u,v in lines.reshape(-1,4)
                  if u-x >= 32 and abs(v-y) >= 32}
        return len(slopes) == 2

    # Check the lane beyond the small proposal. A single white stripe or
    # horizontal zebra crossing is insufficient evidence of a dashed lane.
    rgb = np.asarray(im.resize((960,540)))[270:465]
    gray = cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY).astype(np.float32)
    white = (gray - cv2.blur(gray,(35,35)) > 22) & (np.ptp(rgb,axis=2) < 42)
    _, _, rects, _ = cv2.connectedComponentsWithStats(white.astype(np.uint8))
    x,y,u,v = box
    left, right = x*960/im.width-30, u*960/im.width+30
    marks = [(a+w/2,b+h/2,w,h) for a,b,w,h,area in rects[1:]
             if 4 <= w <= 66 and 3 <= h <= 30 and area >= 15 and area >= w*h*.25
             and left <= a+w/2 <= right]
    pairs = [(a,b) for a,b,w,h in marks for c,d,p,q in marks
             if w < c-a < 3*w and abs(b-d) <= max(2,h*.35)
             and .5*w <= p <= 2*w and .5*h <= q <= 2*h]
    for a,b in pairs:
        if not y*540/im.height-280 <= b <= v*540/im.height-270:
            continue
        for c,d in pairs:
            if 10 <= d-b <= 85 and abs(c-a) <= 2*(d-b):
                slope = (c-a)/(d-b)
                if any(10 <= f-d <= 95 and abs(e-c-slope*(f-d)) < 8 for e,f in pairs):
                    return True
    return False


def flat_markings(im, box, broad):
    """Look for bright paint without a dark lip between two asphalt flanks."""
    import cv2
    import numpy as np

    patch = np.asarray(im.crop(box).resize((480, 180)))
    gray = cv2.cvtColor(patch, cv2.COLOR_RGB2GRAY).astype(np.int16)
    pavement = np.median(gray)
    r, g, b = cv2.split(patch.astype(np.int16))
    yellow = (r - b > 22) & (g - b > 13) & (r >= g - 2)
    bright = (gray > pavement + 22) | (yellow & (gray > pavement + 5))
    if bright.mean() < .008:
        return False
    for step in (4, 8, 16, 28):
        center = gray[step:-step]
        flanks = np.minimum(gray[:-2*step], gray[2*step:])
        dark = ((flanks - center > 16) & (center < pavement - 12)).astype(np.uint8)
        # Allow gaps between separate black modules and slanted side entrances.
        support = cv2.boxFilter(dark, cv2.CV_32F, (96, 10), normalize=False,
                                borderType=cv2.BORDER_CONSTANT)
        if support.max() >= 120:
            return False
    return broad or (gray < pavement - 20).mean() < .035


def corroborated_side(hit):
    """Independent views can support a driveway strip beside painted lines."""
    if hit.get("scale") != "local-rubber" or hit.get("strip_contrast", 0) < 40:
        return False
    if hit.get("verification") == "side-extension":
        close, wide = hit.get("side_gaps", (0, 0))
        return min(close, wide) >= .015
    if hit.get("verification") == "neighbor":
        close, wide = hit.get("neighbor_gaps", (0, 0))
        return close >= .02 and wide >= -.01
    return False


def band_supported(strong, gap, paint, hit=None):
    if paint[0] < 0 and paint[1] < 0 and not (
        strong and hit and corroborated_side(hit)
    ):
        return False
    if gap[0] < -.015 and gap[1] < 0:
        return False
    return strong or (gap[0] >= .005 and gap[1] >= 0)


def confirm_band(m, im, hit):
    """Contrast ambiguous bands with curbs, vehicles and painted arrows."""
    if hit.get("structure") not in ("oriented-band", "band", "modular-band", "worn"):
        return True
    strong = hit["score"] >= .17 or hit["structure"] == "modular-band"
    import torch
    from bump_context import POS, contexts
    from perception_schedule import encode

    positives = POS + [
        "a segmented rubber speed bump with traffic posts mounted on it",
        "a temporary metal speed hump across the road",
        "a black and yellow speed bump between two zebra crossings",
    ]
    negatives = [
        "a yellow and black painted curb next to the grass",
        "a white direction arrow painted on the asphalt",
        "a white lane line underneath the back of a car",
        "a bridge expansion joint across a highway",
        "a shadow from a car over painted lane markings",
        "the rear bumper of a vehicle",
        "a solid concrete crash barrier on a bridge",
        "a yellow and black curb alongside a sidewalk with trees",
    ]
    if not hasattr(m, "band_bank"):
        tokens = m.proc(text=positives + negatives + PAINT + ROAD_DISTRACTORS,
                        padding="max_length", return_tensors="pt")
        with torch.inference_mode():
            vectors = m.model.get_text_features(**{k: v.to(m.device) for k, v in tokens.items()})
            m.band_bank = torch.nn.functional.normalize(vectors.float(), dim=-1)
    scores = (encode(m, list(contexts(im, hit["box"]))) @ m.band_bank.T).cpu().numpy()
    positive = scores[:, :len(positives)].max(1)
    split = len(positives) + len(negatives)
    gap = positive - scores[:, len(positives):split].max(1)
    paint = positive - scores[:, split:split+len(PAINT)].max(1)
    distractors = positive - scores[:, -len(ROAD_DISTRACTORS):].max(1)
    hit["road_gaps"] = [round(float(v), 5) for v in distractors]
    # Curbs and road barriers can adjoin real humps. Only veto a strong
    # two-view mismatch without independent supporting evidence.
    if (max(distractors) < -.03 and not corroborated_side(hit)
            and hit.get("verification") != "transverse-track"):
        return False
    hit["paint_gaps"] = [round(float(v), 5) for v in paint]
    hit["band_gaps"] = [round(float(v), 5) for v in gap]
    if not band_supported(strong, gap, paint, hit):
        return False
    broad = hit.get("scale") == "road-context"
    if broad or paint[1] < 0:
        if lane_pattern(im, hit["box"], broad):
            return False
        if flat_markings(im, hit["box"], broad) and not textured_strip(im, hit["box"]):
            return False
    return True


def prefetch_strips(images, pool):
    """Only fully decoded video frames. Do not prefetch on lazy image handles."""
    for im in images:
        if hasattr(im, "_bump_route") and not hasattr(im, "_strip_future"):
            im._strip_future = pool.submit(textured_strip, im, (0, 0, *im.size))


def fuse(m, images, rows, proposed):
    """Recover worn modules only when the specialist had no proposal."""
    from frame_recall import supplement

    if not len(images) == len(rows) == len(proposed):
        raise ValueError("bump fusion alignment")
    retry, targets = [], []
    for im, row, seen in zip(images, rows, proposed):
        future = getattr(im, "_strip_future", None)
        if future is not None:
            del im._strip_future
            if row or seen:
                future.cancel()
        if row:
            row[:] = [h for h in row if confirm_band(m, im, h)]
        elif not seen and (future.result() if future is not None else textured_strip(im, (0, 0, *im.size))):
            retry.append(im)
            targets.append(row)
    if retry:
        supplement(m, retry, targets, labels=["减速带"])


def textured_strip(im, box):
    """Look for worn dark modules with brighter pavement on both sides."""
    import cv2
    import numpy as np

    # Normalize distances to a 720p road view. Include both flanks outside
    # the proposal, but require the strip itself to overlap the proposal.
    gray = np.asarray(im.convert("L").resize((1280, 720))).astype(np.int16)
    x0, y0, x1, y1 = (round(v * s) for v, s in zip(box, (1280/im.width, 720/im.height)*2))
    top, bottom = max(360, y0), min(612, y1)
    if bottom <= top:
        return False
    for gap in (6, 10, 16):
        flank = np.minimum(gray[top-gap:bottom-gap], gray[top+gap:bottom+gap])
        center = gray[top:bottom]
        dark = (flank - center > 18).astype(np.uint8)
        mask = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((2, 5), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((2, 12), np.uint8))
        for contour in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, h = cv2.boundingRect(contour)
            if w < 60 or h > w * .23 or min(x+w, x1) - max(x, x0) < 50:
                continue
            # Painted chevrons and pavement seams can produce long edges.
            # Require thickness and recurring texture inside the dark band.
            support = dark[y:y+h, x:x+w].sum(axis=0)
            if (support >= 3).mean() < .85:
                continue
            profile = np.percentile(center[y:y+h, x:x+w], 20, axis=0)
            if (np.abs(profile[3:] - profile[:-3]) > 10).mean() >= .25:
                return True
    return False


def supported(im, box):
    from road_evidence import structure

    if textured_strip(im, box):
        return True
    evidence = structure(im)
    return evidence["ramp"] or (evidence["wide"] and evidence["diagonal"])


def filter_regions(images, rows):
    """Leave detector boxes, context checks and specialist results untouched."""
    for im, row in zip(images, rows):
        row[:] = [
            hit for hit in row
            if hit["label"] != "减速带"
            or hit.get("scale") not in ("wide", "road")
            or supported(im, hit["box"])
        ]
