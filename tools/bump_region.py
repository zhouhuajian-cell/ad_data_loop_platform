"""Check visual evidence for generic speed bump retrieval windows."""

VERSION = "bump-fusion-1.0-rc2"


def confirm_band(m, im, hit):
    """Contrast ambiguous bands with curbs, vehicles and painted arrows."""
    if hit.get("structure") not in ("oriented-band", "band") or hit["score"] >= .17:
        return True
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
        tokens = m.proc(text=positives + negatives, padding="max_length", return_tensors="pt")
        with torch.inference_mode():
            vectors = m.model.get_text_features(**{k: v.to(m.device) for k, v in tokens.items()})
            m.band_bank = torch.nn.functional.normalize(vectors.float(), dim=-1)
    scores = (encode(m, list(contexts(im, hit["box"]))) @ m.band_bank.T).cpu().numpy()
    gap = scores[:, :len(positives)].max(1) - scores[:, len(positives):].max(1)
    hit["band_gaps"] = [round(float(v), 5) for v in gap]
    return gap[0] >= .005 and gap[1] >= 0


def fuse(m, images, rows, proposed):
    """Recover worn modules only when the specialist had no proposal."""
    from frame_recall import supplement

    if not len(images) == len(rows) == len(proposed):
        raise ValueError("bump fusion alignment")
    retry, targets = [], []
    for im, row, seen in zip(images, rows, proposed):
        if row:
            row[:] = [h for h in row if confirm_band(m, im, h)]
        elif not seen and textured_strip(im, (0, 0, *im.size)):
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
