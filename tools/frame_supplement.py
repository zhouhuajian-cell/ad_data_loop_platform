"""Independent answer format for weak candidates. No persistent crops."""
import re


def lateral_pose(description):
    return bool(re.search(r"\b(fallen|toppled|overturned|tipped over|knocked over|"
                          r"lying flat|(?:lying |laid )?on (?:its|the|one) side)\b",
                          description.split(" excluding ")[0], re.I))


def verify_pose(image, hit, subject, description, verifier):
    """A wide silhouette or a duplicate detector prompt is not pose evidence."""
    x, y, r, b = hit.get("sam2",{}).get("box",hit["box"])
    w, h = r-x, b-y
    if min(w, h) < 1:
        return None
    # Preserve ground contact; compare mutually exclusive alternatives in one call.
    pad = max(w, h) * .35
    crop = image.crop((max(0, x-pad), max(0, y-pad),
                       min(image.width, r+pad), min(image.height, b+pad)))
    prompt = (f"Inspect the central {subject} and where it contacts the ground. "
              f"A: clearly {description}. B: upright, in normal use or just leaning. "
              "C: obscured, wrong object or ambiguous. Answer only A, B or C.")
    pose = verifier.verify(crop, prompt)
    if pose < .65:
        return None
    return dict(hit, pose_support=round(pose, 4))


def verify_supplement(image, hit, description, verifier):
    from frame_zero_shot import visual_check

    if hit.get("priority") and not hit.get("weak_context"):
        return hit
    x, y, r, b = hit["box"]
    w, h = r-x, b-y
    if min(w, h) < 1:
        return None

    def check(scale, query):
        pad = scale * max(w, h)
        patch = image.crop((max(0, x-pad), max(0, y-pad),
                            min(image.width, r+pad), min(image.height, b+pad)))
        patch.thumbnail((896, 896))
        return visual_check(verifier, patch, query)

    margin = check(.4, description)
    lateral = re.search(r"\b(fallen|toppled|lying flat|lying on (its|the) side)\b", description, re.I)
    if lateral and w < h:
        # An end-on view can be narrow. Require a second scale and an explicit
        # distinction from ordinary upright or parked objects.
        if margin <= 0 or check(.15, description + " visibly down, not upright or parked") < 1:
            return None
    elif margin <= 0:
        if lateral or not hit.get("attribute_margin", 0) >= .015:
            return None
        # Include more of the surroundings for truncated attributes.
        margin = check(.85, description)
        if margin < 1:
            return None
    return dict(hit, secondary_margin=round(margin, 4))


def filter_rows(images, rows, description, verifier):
    for i, (image, row) in enumerate(zip(images, rows)):
        verified = [verify_supplement(image, h, description, verifier) for h in row]
        rows[i] = [h for h in verified if h is not None]
