"""Shared release and model identities for perception consumers."""
import os

RELEASE = "perception-2026.12.21-v4.4"
OBJECT_MODEL = "/opt/ad_mining/yolov8x.pt"
SIGN_MODEL = "/opt/ad_mining/tsr_sign.pt"
SIGN_FALLBACK = "/opt/ad_mining/traffic-signs.pt"


def model_identity(path):
    try:
        stat = os.stat(path)
        return [str(path), stat.st_size, stat.st_mtime_ns]
    except OSError:
        return [str(path), None, None]


def release_record(stage, *models):
    return dict(release=RELEASE, stage=stage, models=[model_identity(path) for path in models if path])


def border_person(box, score, width, height):
    x1, y1, x2, y2 = box
    return bool(score < .75 and width and height and y1 >= .68 and y2 >= .97
                and (x1 <= .02 or x2 >= .98) and (x2-x1)*width >= 1.35*(y2-y1)*height)
