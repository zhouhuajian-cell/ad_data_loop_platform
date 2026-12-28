"""Offline sign geometry experiment. No production imports."""
import ast
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def templates():
    masks = {}
    for name in ("circle", "square", "triangle", "inverted", "diamond", "octagon"):
        mask = np.zeros((80, 80), np.uint8)
        if name == "circle":
            cv2.circle(mask, (40, 40), 39, 1, -1)
        else:
            vertices = {
                "square": [(0, 0), (79, 0), (79, 79), (0, 79)],
                "triangle": [(40, 0), (79, 79), (0, 79)],
                "inverted": [(0, 0), (79, 0), (40, 79)],
                "diamond": [(40, 0), (79, 40), (40, 79), (0, 40)],
                "octagon": [(23, 0), (56, 0), (79, 23), (79, 56),
                            (56, 79), (23, 79), (0, 56), (0, 23)],
            }
            cv2.fillConvexPoly(mask, np.array(vertices[name]), 1)
        masks[name] = mask
    return masks


MASKS = templates()
UNKNOWN = "unknown"


def channels(roi):
    b, g, r = cv2.split(roi.astype(np.int16))
    yield "gray", cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    yield "sat", cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)[:, :, 1]
    for name, delta in (("red", r - np.maximum(b, g)), ("blue", b - np.maximum(r, g))):
        yield name, np.clip(delta + 64, 0, 255).astype(np.uint8)


def candidates(roi, target):
    tx, ty, tw, th = target
    edges = np.zeros(roi.shape[:2], np.uint8)
    layers = []
    for name, plane in channels(roi):
        plane = cv2.GaussianBlur(plane, (3, 3), 0)
        edges |= cv2.Canny(plane, 32, 85)
        if np.ptp(plane) >= 25:
            binary = cv2.threshold(plane, 0, 255, cv2.THRESH_OTSU)[1]
            layers.extend([(name, binary), (name, 255 - binary)])
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    layers.append(("edge", edges))
    distance = cv2.distanceTransform(255 - edges, cv2.DIST_L2, 3)
    for name, layer in layers:
        closed = cv2.morphologyEx(layer, cv2.MORPH_CLOSE, kernel)
        for contour in cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
            x, y, w, h = cv2.boundingRect(contour)
            if (x*y == 0 or x+w >= roi.shape[1] or y+h >= roi.shape[0]
                    or not (.72 <= w/tw <= 1.16 and .72 <= h/th <= 1.16)):
                continue
            offset = max(abs(x+w/2-tx)/tw, abs(y+h/2-ty)/th)
            if offset > .13 or cv2.contourArea(contour) < .37*w*h:
                continue
            mask = np.zeros((h, w), np.uint8)
            cv2.drawContours(mask, [contour], -1, 1, -1, offset=(-x, -y))
            mask = cv2.resize(mask, (80, 80), interpolation=cv2.INTER_NEAREST)
            scores = {k: cv2.countNonZero(mask & m)/cv2.countNonZero(mask | m)
                      for k, m in MASKS.items()}
            best = max(scores, key=scores.get)
            # Measure support on the ideal boundary, including missing sides.
            ideal = cv2.findContours(MASKS[best], cv2.RETR_EXTERNAL,
                                     cv2.CHAIN_APPROX_NONE)[0][0][:, 0]
            u, v = np.rint(ideal * [(w-1)/79, (h-1)/79]).astype(int).T
            hits = distance[y+v, x+u] <= max(1.5, .037*max(w, h))
            weakest = min(part.mean() for part in np.array_split(hits, 8))
            rivals = [s for k, s in scores.items() if k != best and k != "octagon"]
            yield dict(channel=name, label=best, iou=scores[best],
                       margin=scores[best]-max(rivals), aspect=w/h, offset=offset,
                       edge=float(hits.mean()), weakest=float(weakest),
                       oct_gap=scores[best]-scores["octagon"], scale=min(w/tw, h/th))


def decision(pool, strict):
    votes = {}
    for c in pool:
        label = c["label"]
        if label not in ("circle", "square", "triangle"):
            continue
        triangle = label == "triangle"
        ratio = c["aspect"] / (1.12 if triangle else 1)
        if not ((.91 <= ratio <= 1.10) if strict else (.84 <= ratio <= 1.19)):
            continue
        if strict:
            ok = (c["iou"] >= (.88 if triangle else .925) and c["margin"] >= .093
                  and c["edge"] >= .89 and c["weakest"] >= .6
                  and c["offset"] <= .075 and c["scale"] >= .81 and c["oct_gap"] >= .018)
        else:
            ok = (c["iou"] >= (.81 if triangle else .87) and c["margin"] >= .052
                  and c["edge"] >= .76 and c["weakest"] >= .32 and c["oct_gap"] >= .003)
        if ok:
            votes.setdefault(label, set()).add(c["channel"])
    return votes


def fit(image, box):
    x, y, r, b = map(round, box)
    w, h = r-x, b-y
    result = dict(shape=UNKNOWN, loose=UNKNOWN, reason="small_or_clipped")
    if min(w, h) < 24 or min(x, y, image.shape[1]-r, image.shape[0]-b) < 2:
        return result
    if not .79 <= w/h <= 1.34:
        return dict(result, reason="box_aspect")
    pad = max(6, round(max(w, h)*.22))
    left, top = max(0, x-pad), max(0, y-pad)
    pool = list(candidates(image[top:b+pad, left:r+pad], (x+w/2-left, y+h/2-top, w, h)))
    if not pool:
        return dict(result, reason="no_outer_contour")
    loose, strict = decision(pool, False), decision(pool, True)
    result["evidence"] = [{k: round(v, 4) if isinstance(v, float) else v
                           for k, v in c.items()} for c in pool]
    if len(loose) != 1:
        return dict(result, reason="conflict" if loose else "weak_geometry_or_edges")
    label = next(iter(loose))
    result.update(loose=label, reason="strict_threshold")
    if label in strict:
        result["channels"] = sorted(strict[label])
        if len(strict[label]) < 2:
            result["reason"] = "single_channel"
        elif .88 <= (w/h)/(1.12 if label == "triangle" else 1) <= 1.14:
            result.update(shape=label, reason="accepted")
        else:
            result["reason"] = "perspective_risk"
    return result


def evaluate(rows):
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    source = Path("/opt/ue5_synth/tools/batch_replace.py").read_text(encoding="utf-8")
    node, = [n for n in ast.parse(source).body
             if isinstance(n, ast.FunctionDef) and n.name == "std_shape"]
    code = ast.get_source_segment(source, node)
    namespace = {}
    exec(code, namespace)
    print(json.dumps([hashlib.sha256(code.encode()).hexdigest(), cv2.__version__, np.__version__]))
    for row in rows:
        data = Path(row["path"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != row["sha"]:
            raise ValueError("SHA mismatch")
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        for box in row["boxes"]:
            result = fit(image, box)
            result.update(group=row["group"], sha=row["sha"], box=box,
                          std_shape=namespace["std_shape"](image, box))
            print(json.dumps(result), flush=True)


if __name__ == "__main__":
    import subprocess
    import sys

    folder = Path(sys.argv[1]).resolve()
    rows = json.loads((folder / "subset.json").read_text(encoding="utf-8-sig"))
    script = Path(__file__).read_text(encoding="utf8").split('if __name__ ==')[0]
    command = ["ssh", sys.argv[2], "CUDA_VISIBLE_DEVICES='' OPENBLAS_NUM_THREADS=1 "
               "OMP_NUM_THREADS=1 OPENCV_OPENCL_RUNTIME=disabled /opt/ad_mining/venv/bin/python -B -"]
    proc = subprocess.run(command, input=(script + "evaluate(" + ascii(rows) + ")\n").encode(),
                          stdout=subprocess.PIPE, check=True)
    meta, *results = map(json.loads, proc.stdout.splitlines())
    if [(r["sha"], r["box"]) for r in results] != [
            (row["sha"], box) for row in rows for box in row["boxes"]]:
        raise ValueError("Incomplete response")
    print(meta, len(results))
    (folder / "fit.json").write_text(json.dumps(results), encoding="utf8")
