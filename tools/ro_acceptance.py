"""Read-only RC10M acceptance against an isolated IPv4 loopback preview."""
import argparse
import gzip
import hashlib
import http.client
import json
import re
from datetime import datetime, timezone

TASK = "890de4a3a0d44535826c9caf53492da4"
MODEL = "rc10m-front-v1-4178ea42ca6b-acb72cb22996"
ROOT = "/mnt/logs_new/018_LYNK01-001/overseas/Europe/RO/20260916/Vin_device_2M"
CAMERA = "cam_st_x2f_front"
CONTEXT = dict(country="RO", target="交通标牌", scene="前视")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def count(n):
    return type(n) is int and n >= 0


def number(n):
    return type(n) in (int, float)


def present(s):
    return isinstance(s, str) and bool(s.strip())


def getter(base):
    match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{0,4})/?", base)
    check(match and int(match[1]) <= 65535, "只允许 http://127.0.0.1:端口")

    def get(path):
        conn = http.client.HTTPConnection("127.0.0.1", int(match[1]), timeout=60)
        try:
            conn.request("GET", "/api/centers/" + path, headers={"Accept-Encoding": "gzip"})
            response = conn.getresponse()
            check(response.status == 200, f"{path}: HTTP {response.status}")
            data = response.read()
            if response.getheader("Content-Encoding", "").lower() == "gzip":
                data = gzip.decompress(data)
            if path.startswith("ro-images/"):
                check(response.getheader("Content-Type", "").split(";")[0] == "image/jpeg"
                      and data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9"), "JPEG")
                return data
            obj = json.loads(data)
            check(obj["ok"] is True, path)
            return obj
        finally:
            conn.close()

    return get


def trace(row):
    sha = row["image_sha256"]
    check(re.fullmatch("[0-9a-f]{64}", sha) and row["id"] == "ro_" + sha
          and row["asset_sha256"] == sha, "原图摘要")
    check(dict(CONTEXT, origin="real", source_id="frame_screen", task_id=TASK).items()
          <= row.items() and row["eligible"] is True and row["readable"] is True
          and all(present(row[k]) for k in ("asset_key", "target_id", "review_id")), "来源")
    path = row["path"]
    parts = path.removeprefix(ROOT + "/").split("/")
    check(path.startswith(ROOT + "/") and len(parts) >= 4
          and re.fullmatch("0916-[0-9]+", parts[0])
          and all(p not in ("", ".", "..") and "\\" not in p for p in parts)
          and parts[-3] == CAMERA == row["camera"] and parts[-1] == row["name"], "路径")
    m = re.fullmatch(r"([0-9]+)_([0-9]{13})(?:_.*)?\.jpe?g", parts[-1], re.I)
    check(m and count(row["frame"]) and int(m[1]) == row["frame"], "帧号")
    stamp = datetime.fromisoformat(row["captured_at"].replace("Z", "+00:00"))
    check(stamp == datetime.fromtimestamp(int(m[2]) / 1000, timezone.utc), "UTC 时间")
    decision = row["decision"]
    check(decision in ("pending", "approved", "rejected", "withdrawn")
          and (decision == "pending") == (row["review_id"] == "pending")
          and type(row["selected"]) is bool and type(row["included"]) is bool, "复核状态")
    approved = row["selected"] and decision == "approved"
    check(not row["included"] or approved, "未经批准入选")
    return approved


def inspect_image(row, item, scanned):
    check(item["image_sha256"] == row["image_sha256"]
          and re.fullmatch("[0-9a-f]{64}", item["thumb_sha256"]), "证据摘要")
    check((item["width"], item["height"]) == (1920, 1080) and item["boxes"], "原图尺寸或缺框")
    usable = 0
    for box in item["boxes"]:
        x, y, u, v = box["box"]
        check(all(number(n) for n in (x, y, u, v)) and 0 <= x < u <= 1920
              and 0 <= y < v <= 1080, "检测框越界")
        check(number(box["score"]) and .89 <= box["score"] <= 1
              and type(box["usable"]) is bool, "检测分数或标志")
        usable += box["usable"]
    check(number(item["score"]) and item["score"] == max(b["score"] for b in item["boxes"]), "最高分")
    stem = item["sim_stem"]
    if usable:
        # The replay loop assigns the index before incrementing scanned.
        match = isinstance(stem, str) and re.fullmatch(rf"rc10m_{TASK[:10]}_([0-9]{{6}})", stem)
        check(match and int(match[1]) < scanned, "仿真关联")
    else:
        check(stem is None, "无可用框却关联仿真")
    binding = json.dumps([MODEL, .89, item], sort_keys=True).encode()
    check(row["target_id"] == hashlib.sha256(binding).hexdigest(), "target_id 证据绑定")
    return usable


def ratio(a, b):
    return a / b if b else None


def accept(base, rid):
    check(re.fullmatch("[a-zA-Z0-9_-]+", rid), "需求 ID")
    get = getter(base)
    health = get("health")
    check(health["sandbox"] is True and health["demo"] is False, "非隔离真实库")
    detail = get("requirements/" + rid)
    req = detail["requirement"]
    check(detail["id"] == rid and CONTEXT.items() <= req.items(), "需求不匹配")
    evidence = get("ro-evidence")
    s, items, rows = evidence["summary"], evidence["items"], detail["items"]
    check(s and s["task_id"] == TASK and s["model"] == MODEL and s["cut"] == .89
          and present(s["state"]), "任务或模型")
    keys = ("planned", "scanned", "matched", "available", "excluded", "sim_ready")
    planned, scanned, matched, available, excluded, ready = (s[k] for k in keys)
    check(all(count(s[k]) for k in keys) and planned >= scanned >= matched == available + excluded
          and all(present(k) and count(v) for k, v in s["reasons"].items())
          and sum(s["reasons"].values()) == excluded, "扫描或排除统计")
    check(isinstance(items, dict) and isinstance(rows, list)
          and available == len(rows) == len(items) > 0
          and set(items) == {r["id"] for r in rows}, "库存与证据不一致")
    approved = selected = included = boxes = usable = 0
    stems = set()
    for row in rows:
        item = items[row["id"]]
        approved += trace(row)
        selected += row["selected"]
        included += row["included"]
        usable += inspect_image(row, item, scanned)
        boxes += len(item["boxes"])
        if item["sim_stem"]:
            check(item["sim_stem"] not in stems, "仿真 stem 冲突")
            stems.add(item["sim_stem"])
    check(len(stems) == ready, "仿真图片数")
    check((selected, approved) == (detail["selected_count"], detail["approved_count"]), "复核统计")
    qty, low, high = (req[k] for k in ("quantity", "min_real_pct", "max_synthetic_pct"))
    check(count(qty) and qty and all(count(p) and p <= 100 for p in (low, high)), "比例")
    gap = qty - included
    remaining = min(gap, qty * min(high, 100 - low) // 100)
    check(included == min(qty, approved) and detail["quota"] == dict(
        real=included, synthetic=0, gap=gap, real_needed=gap-remaining,
        synthetic_remaining=remaining), "配额")
    samples = []
    for key in sorted(items, key=lambda k: hashlib.sha256(k.encode()).digest())[:10]:
        digest = hashlib.sha256(get("ro-images/" + key)).hexdigest()
        check(digest == items[key]["thumb_sha256"], "缩略图摘要不匹配 " + key)
        samples.append(dict(image_sha256=items[key]["image_sha256"], thumb_sha256=digest))
    return dict(ok=True, id=rid, summary=s, partial=scanned < planned or s["state"] != "review",
                progress=ratio(scanned, planned), match_rate=ratio(matched, scanned),
                available_rate=ratio(available, matched), sim_rate=ratio(ready, available),
                boxes=boxes, usable_boxes=usable, selected=selected, approved_selected=approved,
                quota=detail["quota"], samples=samples, ground_truth_verified=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--id", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(accept(args.base, args.id), ensure_ascii=False, allow_nan=False))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, OverflowError,
            EOFError, http.client.HTTPException) as exc:
        parser.exit(1, f"验收失败: {exc}\n")
