"""Read-only checks shared by delivery preview and formal export."""
import json
import os
import re

def delivery_precheck(job, tsr_out_dir):
    import xml.etree.ElementTree as _ET
    job = str(job or "")
    if not re.fullmatch(r"[A-Z]{2}_[A-Za-z0-9_]+", job or ""):
        return 400, {"ok": False, "error": "invalid job"}
    dp = os.path.join(tsr_out_dir, "walk_" + job)
    ad = os.path.join(dp, "annotations")
    checks = []

    def add(name, status, detail):
        checks.append({"name": name, "status": status, "detail": detail})

    if not os.path.isdir(ad):
        return 404, {"ok": False, "error": "annotations 目录不存在"}
    try:
        try:
            from production_perception import verify_task_evidence
        except ImportError:
            from tools.production_perception import verify_task_evidence
        evidence = verify_task_evidence(dp)
        if evidence:
            add("源感知证据", "PASS", "%d 帧 · %s" % (evidence["frame_count"], evidence["release"]["release"]))
    except (OSError, ValueError, KeyError) as exc:
        add("源感知证据", "FAIL", str(exc))
    anns = sorted(f for f in os.listdir(ad) if f.endswith(".json"))
    add("标注文件", "PASS" if anns else "FAIL", "annotations: %d" % len(anns))
    missing_img = bad_img = bad_bbox = dup_ids = bad_json = 0
    total_targets = 0
    images = set()
    stems = set()
    for fn in anns:
        fp = os.path.join(ad, fn)
        try:
            with open(fp, encoding="utf-8") as f:
                a = json.load(f)
        except Exception:
            bad_json += 1
            continue
        if not isinstance(a, dict) or not isinstance(a.get("objects"), list) or not a["objects"] or not all(isinstance(o,dict) for o in a["objects"]):
            bad_json += 1
            continue
        stem = fn[:-5]
        if stem in stems:
            dup_ids += 1
        stems.add(stem)
        try:
            w,h = float(a["width"]),float(a["height"])
            if not (w.is_integer() and h.is_integer() and min(w,h)>0):
                raise ValueError
        except (ValueError, KeyError, TypeError, OverflowError):
            bad_img += 1
            continue
        imgs = []
        if isinstance(a.get("image"),str) and a["image"]:
            imgs.append(a["image"])
        else:
            missing_img += 1
        for im in imgs:
            ip = os.path.join(dp, im)
            if os.path.commonpath([os.path.realpath(dp), os.path.realpath(ip)]) != os.path.realpath(dp):
                missing_img += 1
                continue
            if os.path.realpath(ip) in images:
                dup_ids += 1
            images.add(os.path.realpath(ip))
            if not os.path.isfile(ip) or os.path.getsize(ip) < 512:
                missing_img += 1
                continue
            try:
                from PIL import Image
                with Image.open(ip) as decoded:
                    if decoded.format not in ("JPEG","PNG") or decoded.size != (w,h):
                        raise ValueError
                    decoded.load()
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                bad_img += 1
        seen = set()
        for o in (a.get("objects") or []):
            total_targets += 1
            oid = o.get("id")
            if oid is None:
                oid = o.get("instance_id")
            if oid is not None:
                if not isinstance(oid, (str,int)):
                    dup_ids += 1
                    continue
                if oid in seen:
                    dup_ids += 1
                seen.add(oid)
            b = o.get("bbox")
            if not (isinstance(b, list) and len(b) == 4):
                bad_bbox += 1
                continue
            try:
                x1, y1, x2, y2 = map(float, b)
            except Exception:
                bad_bbox += 1
                continue
            if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h):
                bad_bbox += 1
    add("标注 JSON 可读", "PASS" if not bad_json else "FAIL",
        "bad_json: %d / %d" % (bad_json, len(anns)))
    add("图片存在", "PASS" if not missing_img else "FAIL",
        "missing/small: %d" % missing_img)
    add("图片完整解码与尺寸一致", "PASS" if not bad_img else "FAIL",
        "bad_image: %d" % bad_img)
    add("标注越界/非法框", "PASS" if not bad_bbox else "FAIL",
        "bad_bbox: %d / targets: %d" % (bad_bbox, total_targets))
    add("对象 ID 重复", "PASS" if not dup_ids else "FAIL",
        "duplicate_ids_or_stems: %d" % dup_ids)

    xd = os.path.join(dp, "prelabels")
    xmls = [f for f in os.listdir(xd) if f.endswith(".xml")] if os.path.isdir(xd) else []
    bad_xml = 0
    for fn in xmls:
        try:
            _ET.parse(os.path.join(xd, fn))
        except Exception:
            bad_xml += 1
    add("XML 可解析", "PASS" if xmls and not bad_xml else ("WARN" if not xmls else "FAIL"),
        "xml files: %d, parse_errors: %d" % (len(xmls), bad_xml))
    if xmls and len(xmls) != len(anns):
        add("XML 与图片数量", "WARN", "xml %d vs annotations %d" % (len(xmls), len(anns)))
    else:
        add("XML 与图片数量", "PASS" if xmls else "WARN",
            "xml %d / annotations %d" % (len(xmls), len(anns)))

    sm = {}
    for fn in ("summary.json", "task.json"):
        fp = os.path.join(dp, fn)
        if os.path.isfile(fp):
            try:
                with open(fp, encoding="utf-8") as f:
                    sm = json.load(f)
                break
            except Exception:
                pass
    if sm:
        expected = sm.get("frames", sm.get("ok"))
        if type(expected) is int:
            add("summary 帧数一致", "PASS" if expected == len(anns) else "FAIL",
                "summary frames=%s annotations=%d" % (expected, len(anns)))
        if sm.get("training_eligible") is not True:
            add("训练资格", "WARN", "未获得训练资格，仅供预览或复核")
    passed = all(c["status"] != "FAIL" for c in checks)
    return 200, {"ok": True, "job": job, "pass": passed,
            "checks": checks}
