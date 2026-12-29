#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render_selected.py — 对指定的一组帧做仿真（复用 V4.11 渲染器）"""
import argparse
import json
import os
import cv2
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def square_counts():
    return dict(total=0, wide=0, qc3_checked=0, qc3_hits=0, qc3_unavailable=0,
                qc3_candidate=0, qc3_hold=0, qc3_exception=0, original_pass=0, review_located=0,
                review_missing=0, review_defect=0, blocked=0)


def annotate_squares(original, delivered, objects, records, counts, model_getter):
    """Attach secondary review evidence without changing the independent QC."""
    from tsr_square_qc import evaluate
    from tsr_square_defects import detect_defects
    by_index = {r["object_index"]: r for r in records}
    for index, obj in enumerate(objects):
        if obj.get("scene_shape") != "square":
            continue
        rec = by_index.get(index, {})
        model = None
        if rec.get("status") == "unchecked" and rec.get("reason") == "no_matching_detection":
            try:
                model = model_getter()
            except Exception:
                model = None
        try:
            hints = detect_defects(original, delivered, obj)
            info = evaluate(delivered, obj, rec, model, hints)
        except Exception as exc:
            print("Square review unavailable:", type(exc).__name__, flush=True)
            info = dict(location="unavailable", semantic="unverified",
                        decision="review_defect", defects=["review_unavailable"],
                        class_id=None, iou=None, confidence=None)
        obj["square_qc"] = info
        counts["total"] += 1
        counts["wide"] += int(info["location"] == "wide")
        counts[info["decision"]] += 1


def supplement_squares(objects, records, counts, client, jpeg, digest):
    """Retain the original gate and route extra evidence without approving it."""
    indexed = {r["object_index"]: r for r in records}
    for i, obj in enumerate(objects):
        record = indexed.get(i, {})
        if (obj.get("scene_shape") != "square" or record.get("status") != "unchecked"
                or record.get("reason") != "no_matching_detection"
                or (record.get("pixel_check") or {}).get("passed") is not True):
            continue
        result = dict(model="QC3", cut=.75, matched=False, unavailable=True,
                      confidence=None, iou=None, class_id=None, mode=None,
                      route="exception", review_only=True)
        if client is not None and digest:
            try:
                evidence = client.check(jpeg, digest, obj["bbox"])
                if evidence["unavailable"] is False:
                    hit = evidence["matched"]
                    if type(hit) is not bool:
                        raise ValueError("invalid QC3 result")
                    if hit and not (type(evidence["confidence"]) in (float, int) and
                                    type(evidence["iou"]) in (float, int) and
                                    .75 <= evidence["confidence"] <= 1 and
                                    .50 <= evidence["iou"] <= 1 and
                                    evidence["mode"] in ("crop", "full") and
                                    type(evidence["class_id"]) is int and
                                    0 <= evidence["class_id"] < 7):
                        raise ValueError("invalid QC3 hit")
                    result.update(unavailable=False, matched=hit)
                    if hit:
                        for key in ("confidence", "iou", "class_id", "mode"):
                            result[key] = evidence[key]
            except Exception as exc:
                print("QC3 unavailable:", type(exc).__name__, flush=True)
        hints = obj.get("square_qc", {})
        rc = obj.get("rc10m_check") or {}
        if (not result["unavailable"] and not rc.get("unavailable") and
                type(rc.get("matched")) is bool and hints.get("location") != "unavailable" and
                not any(code in ("review_unavailable","defect_analysis_error","invalid_image",
                                 "image_size_mismatch","invalid_bbox","invalid_object")
                        for code in hints.get("defects", []))):
            if hints.get("decision") == "review_defect":
                result["route"] = "hold"
            elif hints.get("decision") in ("review_missing", "review_located") and hints.get("defects") == []:
                if not result["matched"]:
                    result["route"] = "hold"
                elif rc["matched"] and hints.get("semantic") != "conflict" and result["class_id"] not in (2,5):
                    result["route"] = "candidate"
        obj["qc3_check"] = result
        counts["qc3_unavailable" if result["unavailable"] else "qc3_checked"] += 1
        counts["qc3_hits"] += int(result["matched"])
        counts["qc3_" + result["route"]] += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--country", default="BR")
    ap.add_argument("--signs-dir", default="/data/tsr_library_v2")
    ap.add_argument("--pin-class", default="")
    ap.add_argument("--jobs-progress", default="")
    a = ap.parse_args()

    items = json.load(open(a.list, encoding="utf-8"))
    os.makedirs(a.out, exist_ok=True)
    ann = os.path.join(a.out, "annotations")
    os.makedirs(ann, exist_ok=True)

    from tsr_engine import check_frame
    from replace_sign import detect_signs, load_sign, sign_mask
    from batch_replace import list_signs, std_shape, asset_shape
    from tsr_sign_render import render_sign
    from tsr_shape_guard import asset_geometry



    total = len(items)
    ok = fail = 0
    qc_unchecked = 0
    t0 = time.time()
    verification = None
    verified = 0
    squares = square_counts()
    routes = {"candidate": [], "hold": [], "exception": []}
    import re
    def is_loop(name):
        return bool(re.fullmatch(r"rc10m_[a-f0-9]{10}_[0-9]{6}",str(name)))
    loop = any(is_loop(x.get("stem","")) for x in items)
    reasons = {}
    if loop:
        from rc10m_loop import Inference, verify_render, save
        verification = Inference()
        qc3 = None
        try:
            from tsr_qc3_cpu import Client
            qc3 = Client()
        except Exception as exc:
            print("QC3 unavailable:", type(exc).__name__, flush=True)

    def wp(cur, extra=None):
        if not a.jobs_progress:
            return
        d = {"phase": "running", "done": cur, "total": total,
             "ok": ok, "fail": fail, "qc_unchecked": qc_unchecked,
             "elapsed": round(time.time() - t0, 1), "alive": True}
        if extra:
            d.update(extra)
        if loop:
            d.update(model="RC10M",rechecked=verified,reasons=reasons,square_summary=squares)
            save(a.jobs_progress,d)
            return
        try:
            json.dump(d, open(a.jobs_progress, "w", encoding="utf-8"),
                      ensure_ascii=False)
        except Exception:
            pass

    if loop:
        from rc10m_countries import assets, normalize, check_review
        try:
            if not all(is_loop(it.get("stem","")) for it in items):
                raise ValueError("禁止混用不同检测来源")
            a.country=normalize(a.country)
            table=assets(a.signs_dir,a.country)
            if a.pin_class and a.pin_class not in table:
                raise ValueError("所选素材不可用，请重新选择本国素材")
        except Exception as exc:
            wp(0,{"phase":"failed","alive":False,"error":str(exc)[:150]})
            return 2
    else:
        table=list_signs(a.signs_dir,a.country)
    print("素材表 %d 项" % len(table), flush=True)
    wp(0)

    for i, it in enumerate(items):
        p = it.get("path") or ""
        stem = it.get("stem") or os.path.basename(p)
        if not p or not os.path.isfile(p):
            fail += 1
            wp(i + 1); continue

        record = None
        if is_loop(stem):
            import numpy as np
            from rc10m_loop import restore, materials
            try:
                with open(p, "rb") as image:
                    raw = image.read()
                im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
                record = restore(stem, p, a.country, raw, im)
                check_review(record)
            except Exception as exc:
                print("RC10M input rejected:", exc, flush=True)
                reasons[stem]=str(exc)[:100] if isinstance(exc, ValueError) else "源图、检测记录或国家校验失败"
                fail += 1
                wp(i+1); continue
        else:
            im = cv2.imread(p)
        if im is None:
            fail += 1
            wp(i + 1); continue
        H, W = im.shape[:2]

        try:
            dets = record["dets"] if record else detect_signs(p, conf=0.25)
        except Exception as e:
            print("  detect fail %s: %s" % (stem[:30], e), flush=True)
            fail += 1
            wp(i + 1); continue

        objects = []
        reason = "无同形素材"
        out_im = im

        for d in dets:
            if record and not d["usable"]: continue
            cls = d.get("class") or d.get("cls") or ""
            sh = std_shape(im,d["bbox"])
            if record and sh != d["shape"]: continue
            candidates=materials(table,sh,a.pin_class,record["sha"]) if record else [(nm,p) for nm,p in table.items()
                        if (nm==a.pin_class or nm.rsplit(".",1)[0]==a.pin_class
                            if a.pin_class else nm==cls or nm.startswith(cls+"_"))
                        and asset_geometry(p)[0]==sh]
            if not candidates: continue
            try:
                for attempt,(cls_name,path) in enumerate(candidates):
                    if attempt >= 5: break
                    asset = load_sign(path)
                    candidate, info = render_sign(out_im,d["bbox"],asset,sh,neighbors=[z["bbox"] for z in dets if z is not d])
                    if info.get("ok"): break
                    reason = info.get("reason") or "渲染检查未通过"
                else: continue
                if not info.get("ok"): continue
                out_im,bb46=candidate,info["bbox"]
                objects.append({
                    "class": cls_name,
                    "category": cls_name.split("_")[0],
                    # P0-FIX: 最终输出框必须对应实际渲染位置
                    "bbox": [round(float(v), 1) for v in bb46],
                    # 原检测框单独保留，用于回溯
                    "source_bbox": [round(float(v), 1) for v in d["bbox"]],
                    "score": round(float(d.get("conf") or 0), 3),
                    "material": os.path.basename(path),
                    "renderer": info["renderer"], "shape":sh, "scene_shape":sh, "projected_points":info.get("projected_points"),
                    "orig_class": cls,
                    "orig_conf": round(float(d.get("conf") or 0), 3),
                })
            except Exception as e:
                print("  render fail %s: %s" % (stem[:30], e), flush=True)
                continue

        if not objects:
            if record: reasons[stem]=reason
            fail += 1
            wp(i + 1); continue

        out_jpg = os.path.join(a.out, stem + "_composed.jpg")

        # ---- 先编码，检查实际将交付的像素，避免检查通过后再次压缩改变结果 ----
        encode_ok, encoded = cv2.imencode(
            ".jpg", out_im, [cv2.IMWRITE_JPEG_QUALITY, 95])
        if not encode_ok:
            raise RuntimeError("JPEG encoding failed")

        delivered = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        if delivered is None:
            raise RuntimeError("JPEG decoding failed")

        qstatus, quality_records = check_frame(im, delivered, objects)

        if qstatus == "failed":
            if record:
                reasons[stem]="合成后像素或位置检查未通过"
                blocked = sum(obj["scene_shape"] == "square" for obj in objects)
                squares["total"] += blocked
                squares["blocked"] += blocked
            fail += 1
            print(json.dumps({"source": p,
                              "quality_reject": quality_records},
                             ensure_ascii=False), flush=True)
            wp(i + 1)
            continue

        # 此后保存的就是刚刚验收过的字节，不再二次编码
        with open(out_jpg, "wb") as output_file:
            output_file.write(encoded.tobytes())

        # unchecked 单独计数：不判失败，转人工复核
        if qstatus == "unchecked":
            qc_unchecked += 1

        if record:
            try:
                record["output_sha"]=verify_render(verification,os.path.abspath(out_jpg),objects,record["cut"])
                verified += int(all(obj["rc10m_check"]["matched"] for obj in objects))
            except Exception as exc:
                print("RC10M verification unavailable:",exc,flush=True)
                for obj in objects:
                    obj["rc10m_check"]={"matched":False,"unavailable":True}
                record["output_sha"]=None
            for obj in objects:
                obj["frame_qc"]=qstatus
                obj["detection_task"]=record["task"]
            if any(obj["scene_shape"] == "square" for obj in objects):
                from auto_qc import _get_model
                annotate_squares(im, delivered, objects, quality_records, squares, _get_model)
                supplement_squares(objects, quality_records, squares, qc3,
                                   os.path.abspath(out_jpg), record["output_sha"])
                for index, obj in enumerate(objects):
                    qc3_check = obj.get("qc3_check")
                    if qc3_check:
                        routes[qc3_check["route"]].append(dict(stem=stem, object_index=index,
                            output_sha=record["output_sha"], bbox=obj["bbox"]))
            if a.country=="RO":
                try:
                    from tsr_ro_notice import after_checks
                    after_checks(a.country,raw,delivered,objects)
                except Exception:
                    for obj in objects:
                        obj.setdefault("ro_notice",dict(schema="tsr-ro-notice-1",advice="unavailable",
                            reasons=["notice_unavailable"],semantic_verified=False))
        json.dump({
            "image": stem + "_composed.jpg",
            "source_image": os.path.basename(p),
            "source_dir": it.get("seq") or "",
            "source_path": p, "country":a.country,
            **({"detection": {k:record[k] for k in ("task","model","sha","cut","min_px","stem","output_sha")}} if record else {}),
            "width": W, "height": H,
            "objects": objects,
            "label_completeness": "synthetic_targets_only",
            "quality": {
                "policy": "pixel_and_position_v1",
                "passed": qstatus == "passed",
                "status": qstatus,
                "semantic_status": "not_checked",
                "objects": quality_records,
            },
            # 明确声明训练资格：像素/位置通过 ≠ 可训练。
            # 还需要：原真实标签完整合并、标定来源、多相机时序验收。
            "training_eligible": False,
            "training_blockers": [
                "no_real_label_merge",
                "no_multi_camera_temporal",
                "semantic_not_checked",
            ],
        }, open(os.path.join(ann, stem + ".json"), "w", encoding="utf-8"),
            ensure_ascii=False, indent=1)
        ok += 1
        print("  [%d/%d] %s -> %s" % (i + 1, total, stem[:40], objects[0]["class"]),
              flush=True)
        wp(i + 1)

    if verification:
        if qc3 is not None:
            qc3.close()
        save(os.path.join(a.out, "qc3_routes.json"),
             dict(version=1, model="QC3", cut=.75, review_only=True, routes=routes))
        verification.close()
        save(os.path.join(a.out,"summary.json"),dict(module="TSR",country=a.country,
            type="render",model="RC10M",from_detect=items[0]["stem"].split("_")[1],count=total,
            ok=ok,fail=fail,verified=verified,square_summary=squares,training_eligible=False))
    wp(total, {"phase": "done", "alive": False})
    print("完成 产出 %d / %d（未检查 %d）" % (ok, total, qc_unchecked), flush=True)


if __name__ == "__main__":
    main()
