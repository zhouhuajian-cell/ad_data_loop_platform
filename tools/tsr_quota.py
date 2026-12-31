"""Country-independent quota scheduler for pre-scanned TSR slots."""
import argparse
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

import cv2
import numpy as np
from tsr_shape_guard import asset_geometry
from validate_tsr_dataset import validate

from tsr_engine import (FAMILY, KEEP, VERSION, fit, corners, recover_panel, normalize_asset, composite)
from perception_pipeline import SIGN_MODEL
def save(path, obj):
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")
    tmp.replace(path)


def prepare(spec, lib, quota):
    import re
    if not re.fullmatch("[A-Z]{2}",spec["country"]):raise ValueError("invalid country")
    from tsr_country import active_release,selected
    release=selected(active_release(),spec["country"])
    if release:
        if spec.get("tsr_release",release.pin)!=release.pin:
            raise ValueError("标牌配额任务版本不一致")
        spec.update(tsr_release=release.pin)
    assets = {}
    totals = Counter()
    for c in spec["classes"]:
        name = c["class"]
        path = (lib / c["material"]).resolve()
        path.relative_to((lib/spec["country"]).resolve())
        if release and (name not in release.classes or
                        hashlib.sha256(path.read_bytes()).digest()!=hashlib.sha256(release.asset(spec["country"],name).read_bytes()).digest()):
            raise ValueError("国家素材与该类别发布记录不匹配")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if c.get("sha256", digest) != digest:
            raise ValueError(f"Asset has changed: {path}")
        shape,direction = asset_geometry(str(path))
        if shape=="triangle" and direction!="up": raise ValueError("expected upright triangle")
        family = FAMILY[shape]
        if name in assets or c.get("shape_family",family)!=family:
            raise ValueError((name, shape, c["shape_family"]))
        im = cv2.imread(str(path), -1)
        if im.ndim != 3 or im.shape[2] != 4:
            raise ValueError(path)
        im=normalize_asset(im)
        count=quota if quota is not None else c['quota']
        if type(count) is not int or count<1: raise ValueError(name)
        assets[name] = im
        c.update(
            shape=shape,
            shape_family=family,
            quota=count,
            sha256=digest,
        )
        totals[family] += count
    spec.update(
        revision="TSR "+VERSION,
        dataset_id=spec.get("dataset_id") or f"{spec['country']}_{len(assets)}_{sum(totals.values())}",
        shape_distribution=dict(totals),
        priority={"match": "same_shape_only"},
        render={"engine": "tsr_engine", "photometry": "local_percentiles"},
    )
    spec.pop("shape_distribution_zh", None)
    spec["name"] = spec["dataset_id"]
    spec.setdefault("task",{}).update(
        total_targets=sum(totals.values()),
        quota_per_class=quota,
        note="review only, counts signs",
    )
    return assets


def detect(model, img):
    result = model.predict(img, conf=0.35, imgsz=1280, verbose=False)[0]
    return [
        dict(bbox=b.xyxy[0].tolist(), category=result.names[int(b.cls.item())])
        for b in result.boxes
    ]


def unmatched(dets, boxes):
    for det in dets:
        if det["category"].lower() in KEEP:
            continue
        x, y, r, b = det["bbox"]
        if not any(
            max(0, min(r, R) - max(x, X)) * max(0, min(b, B) - max(y, Y))
            > 0.45 * (r - x) * (b - y)
            for X, Y, R, B in boxes
        ):
            return True
    return False


def render(img, objs, classes, assets, remaining, model, refine=False):
    out = img.copy()
    occupied = np.zeros(img.shape[:2], bool)
    kept, added = [], []
    boxes = [o["bbox"] for o in objs]
    for idx, o in enumerate(objs):
        if o["class"].lower() in KEEP:
            kept.append(o)
            continue
        fam = FAMILY.get(o["shape"])
        choices = [
            c["class"]
            for c in classes
            if c["shape_family"] == fam and remaining[c["class"]]
        ]
        if not choices:
            return "no_quota_or_shape"
        left, top, right, bottom = o["bbox"]
        ratio = (right - left) / max(1, bottom - top)

        def preference(name):
            h, w = assets[name].shape[:2]
            return (
                fam == "rect_or_square" and abs(h / w - 1) < 0.1,
                abs(np.log(ratio * h / w)) > 0.18,
                -remaining[name],
            )

        for name in sorted(choices, key=preference):
            plan = fit(img, o["bbox"], fam, assets[name], refine)
            if plan:
                nx, ny, nr, nb = plan[4]
                inter = max(0, min(right, nr) - max(left, nx)) * max(
                    0, min(bottom, nb) - max(top, ny)
                )
                if inter >= 0.65 * (
                    (right - left) * (bottom - top) + (nr - nx) * (nb - ny) - inter
                ):
                    break
        else:
            return "geometry_" + str(fam)
        x, y, patch, mask, box, iou, projected_points = plan
        previous=out.copy()
        used_v2 = False
        import os as _os
        if _os.environ.get("TSR_ENGINE_LEGACY", "") != "1":
            import tsr_sim_v2
            v2_res, reason = tsr_sim_v2.clean_2d_render(out, o["bbox"], fam, assets[name])
            if v2_res is None:
                return "tsr_sim_v2_"+reason
            rendered, box, mask2, geometry_iou, iou = v2_res
            if np.any((mask2>0)&occupied):
                return "neighbor"
            for j,bb in enumerate(boxes):
                if j==idx:
                    continue
                l,t,r,b=map(int,bb)
                if np.any(mask2[max(0,t):b,max(0,l):r]):
                    return "neighbor"
            occupied |= mask2>0
            out[:]=rendered
            projected_points=None
            used_v2 = True
        if not used_v2 and not composite(out,plan,[bb for j,bb in enumerate(boxes) if j!=idx],occupied):
            return "neighbor"
        from tsr35_surface import finish_direct
        out,surface_version=finish_direct(previous,out,o["bbox"],box,assets[name],o["shape"],
                                         [bb for j,bb in enumerate(boxes) if j!=idx])
        remaining[name] -= 1
        added.append(
            dict(
                bbox=box,
                source_bbox=o["bbox"],
                detector_bbox=o.get("detector_bbox"),
                panel_quad=o.get("panel_quad"),
                source_shape=o["shape"],
                shape_evidence=o.get("shape_evidence"),
                source_class=o["class"],
                shape=next(c["shape"] for c in classes if c["class"] == name),
                source="synthetic_tsr",
                **{"class": name},
                renderer=surface_version or ("TSR tsr-sim-2.0.0" if used_v2 else "TSR "+VERSION),
                mask_iou=iou,
                projected_points=projected_points,
            )
        )
    if not added:
        return "no_target"
    before = detect(model, img)
    if unmatched(before, boxes):
        return "unmapped_source"
    ok, jpg = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not ok:
        raise IOError("encode")
    after = detect(model, cv2.imdecode(jpg, 1))
    if unmatched(after, [a["bbox"] for a in added + kept]):
        return "residual"
    return jpg, added, kept, before, after


def align_slots(paths):
    """Prefer the newest known shape for the same physical sign.
    Match by image path and tight box overlap, never by filename alone.
    """
    records = {}
    history = {}
    for path in paths:
        ann = json.loads(path.read_text())
        records[path] = ann
        src = str(path.parent.parent / ann["image"])
        layer = path.parent.parent.name
        rank = int(layer[-1]) if layer[-1].isdigit() else 1
        history.setdefault(src, []).extend(
            (rank, o, path) for o in ann["objects"] if o.get("shape") in FAMILY
        )
    for path, ann in records.items():
        src = str(path.parent.parent / ann["image"])
        for obj in ann["objects"]:
            if obj["class"].lower() in KEEP or obj.get("shape") not in FAMILY:
                continue
            x, y, r, b = obj["bbox"]
            matches = []
            for rank, other, origin in history[src]:
                l, t, u, v = other["bbox"]
                inter = max(0, min(u, r) - max(l, x)) * max(0, min(v, b) - max(t, y))
                score = inter / max(1, (r - x) * (b - y) + (u - l) * (v - t) - inter)
                if score >= 0.80:
                    matches.append((rank, score, origin, other))
            if matches:
                _, _, origin, other = max(matches, key=lambda m: m[:2])
                if other["shape"] != obj["shape"] or other["class"].lower() in KEEP:
                    # Replace the record, don't mutate evidence retained by history.
                    idx = ann["objects"].index(obj)
                    ann["objects"][idx] = {**other, "shape_evidence": str(origin)}
    return records


def main():
    if __package__:
        from .perception_engine import detector as YOLO
    else:
        from perception_engine import detector as YOLO

    p = argparse.ArgumentParser()
    p.add_argument("manifest", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--quota", type=int, default=None)
    p.add_argument(
        "--slots",
        type=Path,
        default=Path("/data/avsynth/experiments/tsr_crossshape_test"),
    )
    p.add_argument("--lib", type=Path, default=Path("/data/tsr_library_v2"))
    args = p.parse_args()
    spec = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    if args.quota is not None:
        spec["dataset_id"]=f"{spec['country']}_{len(spec['classes'])}x{args.quota}"
    assets = prepare(spec, args.lib, args.quota)
    spec["base_library"].pop("census_note", None)
    if not assets:
        raise ValueError("empty quota manifest")
    roots = spec["base_library"]["roots"]
    missing = [
        k
        for k in roots
        if not any((args.slots / ("slots_" + k) / "annotations").glob("*.json"))
    ]
    if missing:
        raise FileNotFoundError(f"Missing or empty slot scans: {missing}")
    root = args.out
    root.mkdir(exist_ok=False)
    (root / "annotations").mkdir()
    save(root / "dataset.json", spec)
    from tsr_country import active_release,selected
    release=selected(active_release(),spec["country"])
    model = YOLO(release.detector(spec["country"])[0] if release else SIGN_MODEL)
    if release:
        from perception_engine import traffic_sign_miner
        from tsr_country import country,xml_attributes
        from tsr_mining import iou
        from PIL import Image
        verifier=traffic_sign_miner(dict(expand=False,confidence=.35))
    rem = {c["class"]:c["quota"] for c in spec["classes"]}
    paths = [
        p
        for k in spec["base_library"]["roots"]
        for p in sorted((args.slots / ("slots_" + k) / "annotations").glob("*.json"))
    ]
    records = align_slots(paths)
    save(
        root / "scan_inventory.json",
        dict(
            counts=dict(Counter(p.parent.parent.name for p in paths)),
            distinct_paths=len({a["image"] for a in records.values()}),
            updated_shapes=dict(
                Counter(
                    o["shape"]
                    for a in records.values()
                    for o in a["objects"]
                    if "shape_evidence" in o
                )
            ),
        ),
    )
    random.Random(42).shuffle(paths)

    def scarcity(path):
        objects = records[path]["objects"]
        return min(
            [
                {
                    "octagon": 0,
                    "rect": 1,
                    "rectangle": 1,
                    "square": 2,
                    "triangle": 3,
                }.get(o["shape"], 4)
                for o in objects
                if o["class"].lower() not in KEEP
            ]
            + [5]
        )

    paths.sort(key=scarcity)
    seen = set()
    reasons = Counter()
    frames = 0
    recovery = set()
    first_pass = len(paths)
    # Only retry failed rectangular slots, once. All gates remain enabled.
    for i, path in enumerate(paths):
        refine = i >= first_pass
        if not sum(rem.values()):
            break
        if i % 100 == 0:
            print(i, frames, sum(rem.values()), dict(reasons), flush=True)
            save(
                root / "progress.json",
                dict(processed=i, frames=frames, remaining=rem, reasons=reasons),
            )
        ann = records[path]
        objs = ann["objects"]
        if not any(
            o["class"].lower() not in KEEP
            and FAMILY.get(o["shape"])
            in {c["shape_family"] for c in spec["classes"] if rem[c["class"]]}
            for o in objs
        ):
            reasons["no_demand"] += 1
            continue
        src = path.parent.parent / ann["image"]
        if release and country(ann.get("source_path",str(src)),ann.get("country"))!=spec["country"]:
            reasons["country_mismatch"]+=1
            continue
        import source_frames
        if not src.is_file() and not source_frames.is_reference(str(src)):
            reasons["missing"] += 1
            continue
        data = source_frames.read_bytes(str(src)) if source_frames.is_reference(str(src)) else src.read_bytes()
        key = hashlib.sha256(data).hexdigest()
        if key in seen:
            reasons["duplicate"] += 1
            continue
        img = cv2.imdecode(np.frombuffer(data, np.uint8), 1)
        if img is None:
            reasons["decode"] += 1
            continue
        if path in recovery:
            objs = [recover_panel(img, o) for o in objs]
            if not any(o.get("panel_quad") for o in objs):
                continue
        trial = rem.copy()
        result = render(img, objs, spec["classes"], assets, trial, model, refine)
        if isinstance(result, str):
            if not refine and result == "geometry_rect_or_square":
                paths.append(path)
            elif (
                refine and result == "geometry_rect_or_square" and path not in recovery
            ):
                recovery.add(path)
                paths.append(path)
            with (root / "rejections.jsonl").open("a") as log:
                print(
                    json.dumps(dict(slots=str(path), reason=result, refine=refine)),
                    file=log,
                )
            reasons[result] += 1
            continue
        jpg, added, kept, before, after = result
        if release:
            frame=Image.fromarray(cv2.imdecode(jpg,1)[:,:,::-1])
            review=verifier.match([frame],spec["country"],verification=True)[0]
            for item in added:
                found=next((hit for hit in review if not hit["needs_review"]
                            and hit["fine_code"]==item["class"] and iou(hit["box"],item["bbox"])>=.5),None)
                if found is None:
                    break
                review.remove(found)
                code=item["class"]
                attributes=xml_attributes(release.classes[code])
                speed=release.data["routes"][spec["country"]]["assets"][code].get("speed")
                if code=="max_speed" and not speed:
                    break
                if speed:
                    attributes["fValue"]=str(speed)
                item.update(tsr_release=release.pin,xml=attributes,verification=found,country=spec["country"])
            if any("verification" not in item for item in added):
                reasons["post_render_class_mismatch"]+=1
                continue
        filename = key + "_composed.jpg"
        (root / filename).write_bytes(jpg.tobytes())
        save(
            root / "annotations" / (key + ".json"),
            dict(
                image=filename,
                source_path=str(src),
                source_image=src.name,
                source_slots=str(path),
                source_perception=ann.get("source_perception"),
                refined=refine,
                width=img.shape[1],
                height=img.shape[0],
                objects=added,
                existing_objects=kept,
                dataset=spec["dataset_id"],
                label_completeness="auto_checked",
                detections_before=before,
                detections_after=after,
            ),
        )
        seen.add(key)
        rem = trial
        frames += 1
    report = validate(root, root / "dataset.json", args.lib)
    report.update(remaining=rem, reasons=reasons, release_ready=False)
    save(root / "progress.json", report)
    print(report)
    return 0 if report["structural_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
