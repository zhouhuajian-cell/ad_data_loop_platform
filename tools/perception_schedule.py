"""Bounded proposal, verification and escalation for shared visual perception."""

from collections import Counter
import numpy as np
from perception_features import similarities, rank

VERSION = "visual-schedule-1.1.2-bump"


def batches(values, size=12):
    for start in range(0, len(values), size):
        yield values[start : start + size]


def encode(m, crops):
    """Keep SigLIP's RGB bicubic resize, normalize the uint8 batch on device."""
    import torch

    proc = m.proc.image_processor
    if (
        proc.image_mean != [0.5] * 3
        or proc.image_std != [0.5] * 3
        or not proc.do_resize
        or not proc.do_normalize
        or not proc.do_rescale
        or proc.rescale_factor != 1 / 255
    ):
        return m.features(crops)
    size = proc.size["width"], proc.size["height"]
    with torch.inference_mode():
        if m.cfg.get("bump_stream") and all(im.size == size and im.mode == "RGB" for im in crops):
            # Windows prepared by the video reader are already at encoder size.
            pixels = np.stack([np.asarray(im) for im in crops])
        elif m.cfg.get("bump_router") and len(crops) > 1 and crops[0].size != size:
            from bump_stream import resize_batch
            pixels = np.stack(resize_batch(crops, size, proc.resample))
        else:
            pixels = np.stack([np.asarray(im.resize(size, proc.resample)) for im in crops])
        tensor = torch.from_numpy(pixels).to(m.device).permute(0, 3, 1, 2)
        if m.cfg.get("inference_service"):
            return torch.nn.functional.normalize(
                m.model.get_image_features(pixel_values=tensor).float(), dim=-1
            )
        normalized = (tensor.float() / 127.5 - 1).to(m.dtype)
        return torch.nn.functional.normalize(
            m.model.get_image_features(pixel_values=normalized).float(), dim=-1
        )


def margin(scores, k):
    return float(scores[k] - np.delete(scores, k).max())


def hazard_regions(im):
    """Find red/yellow hazard panels, leaving their identity to the visual verifier."""
    import cv2

    scale = min(1.0, 960 / im.width)
    w, h = round(im.width * scale), round(im.height * scale)
    rgb = np.asarray(im.resize((w, h), 0))
    top = int(0.43 * h)
    r, g, b = cv2.split(rgb[top : int(0.89 * h)].astype(np.int16))
    red = (r - g > 35) & (r - b > 30)
    yellow = (r - b > 40) & (g - b > 28) & (r > 95)
    mask = cv2.morphologyEx(yellow.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    boxes = []
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, a, d = cv2.boundingRect(c)
        if min(a, d) < 16 or not 0.5 < a / d < 2 or a > w * 0.25:
            continue
        lo, hi = max(0, y - d // 2), y + d + d // 2
        # A hazard sign on a red barrier has no red upper rim.
        if y == 0 or red[lo:y, x : x + a].mean() < 0.12 or red[y + d : hi, x : x + a].size == 0:
            continue
        if red[y + d : hi, x : x + a].mean() < 0.12 or yellow[y : y + d, x : x + a].mean() < 0.24:
            continue
        box = tuple(round(v / scale) for v in (x, y + top, x + a, y + top + d))
        boxes.append((a * d, box))
    return [box for _, box in sorted(boxes, reverse=True)[:2]]


def hollow(im, box):
    """Reject solid red panels masquerading as triangular reflectors."""
    patch = np.asarray(im.crop(box).resize((24, 24)), dtype=np.int16)
    red = patch[:, :, 0] - patch[:, :, 1:].max(2)
    return red[11:16, 10:14].mean() < np.percentile(red, 85) * 0.75


def striped_hump(im):
    """Look for repeated diagonal yellow bands spanning the driving lane."""
    import cv2

    w, h = im.size
    roi = im.crop((w // 6, h // 2, 5 * w // 6, int(0.86 * h))).resize((400, 160))
    r, g, b = cv2.split(np.asarray(roi).astype(np.int16))
    yellow = ((r - b > 26) & (g - b > 10) & (r > 85) & (r >= g)).astype(np.uint8)
    # Require substantial paint in the central lane, not just thin edge lines.
    # Keep amber markings; red plastic barriers and a longitudinal centerline
    # can otherwise produce several spurious slopes under perspective.
    paint = yellow & (g * 4 > r * 3) & (g - b > 17)
    columns = cv2.dilate(paint, np.ones((9, 3), np.uint8)).reshape(160, 10, 40).sum(2)
    if (columns >= 18).sum(1).max() < 6:
        return False
    lines = cv2.HoughLinesP(
        cv2.Canny(paint * 255, 50, 100), 1, np.pi / 180, 14, minLineLength=20, maxLineGap=4
    )
    if lines is None:
        return False
    bands = {}
    for x, y, u, v in lines.reshape(-1, 4):
        if not 7 <= abs(v - y) <= abs(u - x) * 1.6 or abs(u - x) < 12:
            continue
        # Require multiple separate stripes with consistent orientation and depth.
        for level in ((y + v) // 40, (y + v + 20) // 40):
            bands.setdefault((level, v > y), set()).add((x + u) // 100)
    return any(len(xs) >= 3 and max(xs) - min(xs) >= 3 for xs in bands.values())


def triangle_regions(im):
    from frame_road_objects import contours

    proposals = sorted((p for t in (18, 10, 45) for p in contours(im, t)), reverse=True)
    boxes = []
    for quality, (x, y, u, v) in proposals:
        if quality < 0.16 or min(u - x, v - y) < 12 or v < 0.5 * im.height:
            continue
        if not any(a <= (x + u) / 2 <= c and b <= (y + v) / 2 <= d for a, b, c, d in boxes):
            boxes.append((x, y, u, v))
        if len(boxes) == 2:
            break
    return boxes


def raised_crossing(im):
    """Look for a row of triangular ramp markings, not just parallel stripes."""
    import cv2

    w, h = im.size
    road = np.asarray(im.crop((w // 8, h // 2, 7 * w // 8, int(0.86 * h))).resize((480, 180)))
    gray = cv2.cvtColor(road, cv2.COLOR_RGB2GRAY)
    mask = cv2.subtract(gray, cv2.blur(gray, (45, 29))) > 24
    marks = []
    for c in cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, a, b = cv2.boundingRect(c)
        if not (14 <= a <= 125 and 5 <= b <= 55 and 1.25 < a / b < 8):
            continue
        part = mask[y : y + b, x : x + a]
        if 0.26 < part.mean() < 0.76 and part[-b // 3 :].mean() - part[: b // 3].mean() > 0.28:
            marks.append((x + a // 2, y + b, a))
    for x, y, a in marks:
        nearby = [u for u, v, d in marks if abs(v - y) < 7 and 0.5 * a < d < 2 * a]
        if len(nearby) >= 3 and max(nearby) - min(nearby) > 80:
            return True
    return False


def propose_road(im, labels):
    from frame_road_objects import TRI, BUMP, BARREL, transverse

    candidates = {}
    if TRI in labels:
        candidates[TRI] = [box for box in triangle_regions(im) if hollow(im, box)]
    if BUMP in labels:
        candidates[BUMP] = transverse(im)
        candidates["ramp"] = raised_crossing(im)
    if BARREL in labels:
        candidates[BARREL] = hazard_regions(im)
    return candidates


def road_checks(m, images, rows, labels, stats, prepared=None):
    from frame_road_objects import TRI, BUMP, BARREL, PROMPTS, bank, pad, transverse

    if not labels.intersection(PROMPTS):
        return
    if not hasattr(m, "road_bank"):
        m.road_bank = bank(m)
    local = {}
    if BUMP in labels:
        from modular_bump import detect
        local = detect(m, images, stats)
        for index, hit in local.items():
            rows[index].append(hit)
    jobs = []
    offset = 0
    for label, (pos, neg) in PROMPTS.items():
        section = slice(offset, offset + len(pos) + len(neg))
        offset = section.stop
        if label not in labels:
            continue
        for i, im in enumerate(images):
            w, h = im.size
            candidates = prepared[i].result() if prepared else propose_road(im, labels)
            if label == BUMP:
                if m.cfg.get("bump_stream"):
                    im._bump_proposal = (candidates[BUMP], candidates["ramp"])
                if i in local:
                    continue
                if candidates[BUMP] < 7 and not candidates["ramp"]:
                    continue
                if hasattr(im, "_bump_structure"):
                    from road_evidence import viable
                    if not viable(im._bump_structure):
                        continue
                boxes = [(w // 8, int(0.52 * h), 7 * w // 8, int(0.85 * h))]
            elif label == TRI:
                boxes = candidates[TRI]
            else:
                boxes = [hit["box"] for hit in rows[i] if hit["label"] == label]
                hazards = candidates[BARREL]
                boxes.extend(hazards)
                rows[i][:] = [hit for hit in rows[i] if hit["label"] != label]
            for box in boxes:
                if label == BUMP:
                    views = [(w // 5, int(0.56 * h), 4 * w // 5, int(0.79 * h)), box]
                else:
                    views = [
                        pad(im, box, p)
                        for p in (
                            (0.45, 0.9)
                            if label == TRI
                            else ((0.75, 1.25) if box in hazards else (0.15, 1.0))
                        )
                    ]
                jobs.append(
                    (
                        i,
                        label,
                        box,
                        views,
                        section,
                        len(pos),
                        candidates.get("ramp"),
                        candidates.get(BUMP, 0),
                    )
                )
    stats["context_views"] += 2 * len(jobs)
    for group in batches(jobs, 6):
        crops = [images[j[0]].crop(b) for j in group for b in j[3]]
        vec = encode(m, crops)
        values = (vec @ m.road_bank.T).cpu().numpy()
        context = (vec @ m.contrast.T).cpu().numpy()
        for j, (i, label, box, _, section, n, ramp, lines) in enumerate(group):
            scores = values[2 * j : 2 * j + 2, section]
            best = scores[:, :n].max(1)
            gap = best - scores[:, n:].max(1)
            if label == BARREL:
                ok = best.min() >= 0.14 and gap.min() >= 0.015 and best.max() >= 0.18
            elif label == TRI:
                ok = best.max() >= 0.15 and gap.min() >= 0.012
            else:
                z = context[2 * j : 2 * j + 2]
                support = z[:, 7:10].max(1) - z[:, 10:16].max(1)

                ok = (
                    best.max() >= 0.14
                    and max(gap.max(), support.min()) >= 0.01
                    and gap.min() >= -0.01
                    and support.mean() > 0
                )
                if not ok and best.min() >= 0.14 and gap.min() >= -0.01:
                    ok = striped_hump(images[i])
                ok = ok and lines >= 7
                if not ok and ramp:
                    best = z[:, 19:21].max(1)
                    gap = best - z[:, 21:24].max(1)
                    ok = best.min() >= 0.15 and gap.min() >= 0.01

            if ok and not any(hit["label"] == label and hit["box"] == box for hit in rows[i]):
                rows[i].append(
                    dict(
                        label=label,
                        box=box,
                        score=round(float(best.max()), 5),
                        verification_margin=round(float(gap.min()), 5),
                        expanded=True,
                        region=label != BARREL,
                        priority=False,
                        scale="road-context",
                    )
                )


def road_reference(m):
    """Infer a route once, including references where generic prompts disagree."""
    from frame_road_objects import PROMPTS, bank

    if m.cls is not None:
        label = m.names[m.cls]
        return label if label in PROMPTS else None
    if not hasattr(m, "road_bank"):
        m.road_bank = bank(m)
    scores = (m.reference @ m.road_bank.T).cpu().numpy()
    routes = []
    offset = 0
    for label, (positive, negative) in PROMPTS.items():
        middle = offset + len(positive)
        end = middle + len(negative)
        confidence = scores[offset:middle].max()
        if confidence >= 0.14 and confidence - scores[middle:end].max() >= 0.015:
            routes.append(label)
        offset = end
    return routes[0] if len(routes) == 1 else None


def distant_proposals(m, images, results, reference, labels, stats):
    """Retry uncertain road objects at native scale without weakening score gates."""
    import cv2

    small = {"锥桶", "路桩", "轮胎", "道路落物"}
    wanted = ({m.names[m.cls]} if reference and m.cls is not None else labels) & small
    if not wanted or (reference and m.cls is None):
        return {}
    required = 0.25 if reference else m.cfg["confidence"]
    crops = []
    for i, (im, boxes) in enumerate(zip(images, results)):
        # Weak or very small boxes suggest that the main view lost detail.
        if not any(
            m.names[int(k)] in wanted and (score < required or min(u - x, v - y) < 30)
            for x, y, u, v, score, k in boxes
        ):
            continue
        w, h = im.size
        left, top = w // 6, int(0.38 * h)
        roi = im.crop((left, top, w - left, int(0.87 * h)))
        crops.append((i, left, top, cv2.cvtColor(np.asarray(roi), cv2.COLOR_RGB2BGR)))
    if not crops:
        return {}
    stats["detail_views"] += len(crops)
    extra = m.detector.predict(
        [c[3] for c in crops],
        imgsz=1280,
        quantize=16 if m.device == "cuda" or m.cfg.get("inference_service") else None,
        conf=required,
        verbose=False,
        device=m.device,
    )
    if len(extra) != len(crops):
        raise ValueError("detail crop count differs")
    return {
        i: [
            [x + l, y + t, u + l, v + t, s, k]
            for x, y, u, v, s, k in result.boxes.data.cpu().tolist()
            if m.names[int(k)] in wanted and s >= required
        ]
        for (i, l, t, _), result in zip(crops, extra)
    }


def schedule(engine, images, ranked):
    import cv2
    from frame_recall import windows
    from frame_road_objects import TRI, BUMP, pad

    if len(images) != len(ranked):
        raise ValueError("ranking and frame counts differ")
    if not images:
        return []
    m = engine.matcher
    cfg = m.cfg
    reference = engine.reference is not None
    labels = set(engine.labels)
    stats = engine.stats
    stats["frames"] += len(images)
    rows = [[] for im in images]
    jobs = []
    if not hasattr(m, "contrast"):
        import torch

        prompts = [
            "a tapered orange traffic cone with a square rubber base",
            "a tall narrow reflective traffic cone",
            "a squat orange plastic water filled road barricade with a handle",
            "a red plastic hollow jersey barrier",
            "a red white striped vertical construction panel",
            "a large stack of orange cones",
            "a large striped orange traffic drum",
            "yellow diagonal stripes painted on a raised speed bump across the road",
            "an asphalt speed hump with yellow chevrons",
            "a yellow raised speed breaker",
            "a series of flat white rumble strips painted on the road",
            "a zebra crosswalk",
            "longitudinal lane lines",
            "a flat hatched box junction",
            "a row of barriers beside a flat highway",
            "a truck driving along a flat road",
            "a faded dirty traffic cone on the road",
            "a small worn traffic cone in the distance",
            "a fallen orange traffic cone lying on the asphalt",
            "a raised pedestrian crossing with white triangles marking the ramp",
            "a striped speed table with white triangles on asphalt",
            "an ordinary flat zebra crossing with no ramp",
            "diagonal hatch markings at road exit",
            "parallel white rumble strips",
        ]
        inputs = m.proc(text=prompts, padding="max_length", return_tensors="pt")
        with torch.inference_mode():
            m.contrast = torch.nn.functional.normalize(
                m.model.get_text_features(**{k: v.to(m.device) for k, v in inputs.items()}).float(),
                dim=-1,
            )
    if reference and not hasattr(engine, "road_label"):
        engine.road_label = road_reference(m)
        if engine.road_label:
            cfg["reference_route"] = engine.road_label
    road = engine.road_label if reference else None
    if road:
        # Use the same contextual checks as object mode before scoring the query.
        road_checks(m, images, rows, {road}, stats)
        for i, (im, row) in enumerate(zip(images, rows)):
            for hit in row:
                box = hit["box"]
                views = [box] if road == BUMP else [pad(im, box, 0.2), pad(im, box, 0.45)]
                if road == BUMP and hit.get("structure") == "modular-band":
                    # A tight fragment can omit both ends of the bump. Compare
                    # the surrounding road at the same user similarity floor.
                    x, y, u, v = box
                    dx, dy = round((u-x)*.7), round((u-x)*.32)
                    views.append((max(0,x-dx), max(0,y-dy), min(im.width,u+dx), min(im.height,v+dy)))
                jobs.extend((i, None, box, None, view) for view in views)
            row.clear()
    prepared = None
    if not reference and labels.intersection((BUMP, TRI, "防撞桶")):
        from concurrent.futures import ThreadPoolExecutor

        if not hasattr(engine, "geometry_pool"):
            engine.geometry_pool = ThreadPoolExecutor(max_workers=2)
        prepared = [
            getattr(im, "_road_future", None) or engine.geometry_pool.submit(propose_road, im, labels)
            for im in images
        ]
    # Object mode discards every generic BUMP box below. The dedicated
    # road pass consumes the original images, not those proposals.
    bump_only = not reference and labels == {BUMP}
    if bump_only and cfg.get("bump_stream") and cfg.get("bump_fusion") and cfg.get("expand"):
        # Use the existing geometry pool while the same batch waits for SigLIP.
        from bump_region import prefetch_strips
        prefetch_strips(images, engine.geometry_pool)
    results = (
        []
        if road or bump_only
        else m.detector.predict(
            [cv2.cvtColor(np.asarray(im), cv2.COLOR_RGB2BGR) for im in images],
            imgsz=1280,
            quantize=16 if m.device == "cuda" or m.cfg.get("inference_service") else None,
            conf=0.25,
            verbose=False,
            device=m.device,
        )
    )
    if not road and not bump_only and len(results) != len(images):
        raise ValueError("detector and frame counts differ")
    proposals = [r.boxes.data.cpu().tolist() for r in results]
    extra = {} if road else distant_proposals(m, images, proposals, reference, labels, stats)
    for i, (im, result) in enumerate(zip(images, proposals)):
        seen = Counter()
        for x, y, u, v, score, k in extra.get(i, []) + result:
            k = int(k)
            label = m.names[k]
            if label not in labels or min(u - x, v - y) < 16:
                continue
            if reference:
                if m.cls != k and sum(seen.values()) >= 4:
                    continue
            elif score < cfg["confidence"] or label in (TRI, BUMP):
                continue
            if seen[k] >= 4:
                continue
            seen[k] += 1
            box = tuple(round(a) for a in (x, y, u, v))
            jobs.append((i, k, box, score, box if reference else pad(im, box, 0.15)))
            if not reference and label == "锥桶" and (v - y) > 2 * (u - x):
                jobs.append((i, k, box, score, box))
            if reference and m.cls == k:
                jobs.append((i, k, box, score, pad(im, box, 0.15)))
                if min(u - x, v - y) < 50 and (v - y) >= 1.6 * (u - x):
                    jobs.append((i, k, box, score, pad(im, box, 0.45)))
        if reference:
            w, h = im.size
            cls = m.names[m.cls] if m.cls is not None else None
            if cls is None:
                regions = windows(w, h)
            else:
                regions = []
            jobs.extend((i, None, box, None, box) for box in regions)
    stats["proposals"] += len(jobs)
    for group in batches(jobs):
        vec = encode(m, [images[j[0]].crop(j[4]) for j in group])
        semantics = (vec @ m.text.T).cpu().numpy()
        contrast = (vec @ m.contrast.T).cpu().numpy()
        if reference:
            similarity = (vec @ m.reference).cpu().numpy()
        for j, (i, k, box, score, _) in enumerate(group):
            specialized = False
            if (m.cls if reference else k) == m.names.index("锥桶"):
                x, y, u, v = box
                # Broad silhouettes also occur on water barriers and work drums.
                if reference and (x <= 1 or u >= images[i].width - 1):
                    continue
                rival = max(contrast[j, 2:7])
                alternative = max(contrast[j, 16:19]) - rival
                if reference and k == m.cls and alternative >= 0.02 and max(contrast[j, 16:19]) >= 0.15:
                    # A worn surface can lose its usual colour. Only use this
                    # alternative prompt on a low-chroma, tapered-size candidate.
                    rgb = np.asarray(images[i].crop(box))
                    specialized = (v - y) >= 1.35 * (u - x) and np.percentile(
                        rgb.max(2) - rgb.min(2), 85
                    ) < 55
                if not specialized:
                    if (
                        0.8 < (v - y) / (u - x) < 1.6
                        and margin(semantics[j], m.names.index("锥桶")) < 0.04
                    ):
                        continue
                    if max(contrast[j, :2]) < rival:
                        continue
            if reference:
                score = float(similarity[j])
                if score < cfg["similarity"] or (
                    not specialized
                    and not road
                    and m.cls is not None
                    and margin(semantics[j], m.cls) < 0.004
                ):
                    continue
                label = cfg.get("reference_label", "参考图相似区域")
            else:
                if margin(semantics[j], k) < 0.005:
                    continue
                label = m.names[k]
            if not reference and any(h["box"] == box and h["label"] == label for h in rows[i]):
                continue
            rows[i].append(
                dict(
                    label=label, box=box, score=round(score, 5), region=k is None, priority=k is not None
                )
            )
    if not reference:
        road_checks(m, images, rows, labels, stats, prepared)
    # Index priority cannot admit a hit. Only escalate unresolved ranked frames.
    for i, priority in enumerate(ranked):
        if road or not priority or rows[i]:
            continue
        if stats["grounded_frames"] * 48 >= stats["frames"]:
            stats["budget_skips"] += 1
            continue
        stats["grounded_frames"] += 1
        engine.merge(images[i], rows[i])
        if reference and m.cls is not None and rows[i]:
            crops = [images[i].crop(hit["box"]) for hit in rows[i]]
            checks = (encode(m, crops) @ m.text.T).cpu().numpy()
            rows[i][:] = [hit for hit, check in zip(rows[i], checks) if margin(check, m.cls) >= 0.004]
        if not reference and rows[i]:
            from frame_fusion import verify_road_context

            verify_road_context(m, [images[i]], [rows[i]])
    if reference and not road and cfg.get("visual_box"):
        from perception_prompt import supplement
        supplement(engine,images,rows,ranked)
    if reference:
        pending = [(i, hit) for i, row in enumerate(rows) for hit in row if "appearance" not in hit]
        for group in batches(pending, 6):
            tokens = engine.features([images[i].crop(hit["box"]) for i, hit in group])
            global_scores, local = similarities(engine.reference, tokens)
            for (_, hit), a, b in zip(group, global_scores, local):
                hit.update(
                    appearance=float(a),
                    patch_support=float(b),
                    rank_score=float(rank(hit["score"], a, b)),
                )
        for row in rows:
            if row:
                row[:] = [max(row, key=lambda hit: hit["rank_score"])]
        if cfg.get("mask_preview"):
            from perception_prompt import refine_masks
            for image,row in zip(images,rows):
                if row and row[0].get("source")=="yoloe-11s-seg":
                    refine_masks(image,row)
    return rows
