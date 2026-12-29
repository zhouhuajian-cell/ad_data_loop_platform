"""Recheck the sealed RO pilot on the receiving machine and generate a private offline review."""
import argparse
from collections import Counter
import csv
import datetime
import json
import os
from pathlib import Path
import subprocess
import tarfile
import zipfile

if __package__:
    from . import tsr_p2_source as src
    from . import tsr_p2_context as context
    from . import tsr_p2_selection as selection
else:
    import tsr_p2_source as src
    import tsr_p2_context as context
    import tsr_p2_selection as selection

ROOT = "/data/tsr_p0_runs/ro-p2-890de4a3-20261229-v2/review"
RECEIPT = "58073e21a984ff47468ca7ca9390efd3da856ae8653715cc9502c994dde09f0d"
CODE = Path(__file__).resolve().parent


def receive(dest, digest=RECEIPT):
    """Trust the separate receipt digest. Stream only members named by its verified manifest."""
    remote = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "root@10.2.248.34"]
    def fetch(name, pin, target=None):
        path = dest / name if target is None else target
        if not path.exists():
            raw = subprocess.check_output(remote + ["cat " + ROOT + "/" + name])
            src.require(src.digest(raw) == pin, "changed remote file")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as out:
                out.write(raw)
        return json.loads(src.checked(path, pin))

    receipt = fetch("receipt.json", digest)
    fetch("checks.json", src.package._digest(receipt["checks"]))
    pin = src.package._digest(receipt["package"])
    root = dest / pin
    manifest = fetch("packages/" + pin + "/manifest.json", pin, root / "manifest.json")
    expected = {"manifest.json": pin}
    for entry in manifest["frames"]:
        fid = src.package._digest(entry["frame_id"])
        for ext, key in [(".jpg", "image_sha256"), (".xml", "xml_sha256"), (".json", "json_sha256")]:
            expected[fid + ext] = entry[key]
    if len(list(root.iterdir())) < len(expected):
        cmd = ["tar -C " + ROOT + "/packages/" + pin + " -cf - ."]
        with subprocess.Popen(remote + cmd, stdout=subprocess.PIPE) as ssh:
            try:
                with tarfile.open(fileobj=ssh.stdout, mode="r|") as archive:
                    for item in archive:
                        if item.isdir() and item.name in (".", "./"):
                            continue
                        name = item.name[2:] if item.name.startswith("./") else item.name
                        src.require(name in expected and item.isfile() and 0 < item.size < 16000000,
                                    "unexpected archive member")
                        raw = archive.extractfile(item).read()
                        src.require(src.digest(raw) == expected.pop(name), "trial bytes changed")
                        path = root / name
                        if path.exists():
                            src.checked(path, src.digest(raw))
                        else:
                            with path.open("xb") as out:
                                out.write(raw)
                ssh.stdout.read()
            finally:
                ssh.stdout.close()
            src.require(not ssh.wait() and not expected, "incomplete receipt")
    return src.package.readback(root)


def pack(root, package, receipt):
    files = {package.name + "/" + p.name: p for p in package.iterdir()}
    files["receipt.json"] = root / "receipt.json"
    path = root / "RO-semantic-prelabel.zip"
    if not path.exists():
        tmp = root / (".zip-%s.partial" % os.getpid())
        with zipfile.ZipFile(tmp, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as archive:
            for name, file in sorted(files.items()):
                archive.writestr(name, file.read_bytes())
        tmp.rename(path)
    with zipfile.ZipFile(path) as archive:
        src.require(len(archive.namelist()) == len(files) and set(archive.namelist()) == files.keys(),
                    "archive member list")
        for name, p in files.items():
            src.require(archive.read(name) == p.read_bytes(), "archive byte mismatch")
    info = dict(package=receipt["package"], bytes=path.stat().st_size, sha256=src.file_sha(path),
                files=len(files), archive=path.name)
    src.put(root / "verified.json", info)
    return info


def verify_inputs(args):
    """Recalculate the cohort and distinguish prior ledger decisions from the review selection."""
    import cv2
    import numpy as np
    dest, meta = args.destination, args.evidence
    receipt = json.loads(src.checked(dest / "receipt.json", args.receipt))
    checks = json.loads(src.checked(dest / "checks.json", receipt["checks"]))
    trial = json.loads(src.checked(args.trial / "receipt.json", receipt["trial_receipt"]))
    decisions = json.loads(src.checked(args.trial / "decisions.json", trial["decisions"]))
    summary = json.loads(src.checked(meta / "context.json", receipt["context"]))
    src.require(receipt["source"] == trial["source"] == src.PIN and receipt["context"] == trial["context"]
                and receipt["trial"] == trial["package"] and not receipt["training_eligible"],
                "wrong P1 or trial")
    data = src.records(args.package)
    src.require(src.file_sha(args.tasks / "frames.json") == src.TASK_PIN, "task mismatch")
    task_rows = src.read(args.tasks / "frames.json")
    labels = {}
    for i, task in enumerate(task_rows, 1):
        fid = task["frame_id"]
        labels[fid] = i
        src.checked(args.tasks / "images" / (fid + ".jpg"), fid)
    rows = summary["rows"]
    src.require(rows.keys() == data.keys() == labels.keys(), "different task population")
    def collect(folder):
        m = src.package.readback(folder)
        src.require(m["mode"] == "prelabel" and not m["training_eligible"]
                    and not m["labels_complete"], "unexpected qualification")
        return {f["frame_id"]: src.read(folder / (f["frame_id"] + ".json"))["record"]
                for f in m["frames"]}

    trial_dir = args.trial / src.package._digest(trial["package"])
    pilot_dir = dest / src.package._digest(receipt["package"])
    all_trials = collect(trial_dir)
    chosen = collect(pilot_dir)

    def original(frame):
        raw = src.checked(args.tasks / "images" / (frame["frame_id"] + ".jpg"), frame["frame_id"])
        return cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)

    keys, recomputed = selection.choose(all_trials, rows, original)
    src.require(keys == list(chosen) and checks == recomputed and
                len(keys) == receipt["selected"] == receipt["distinct_tracks"], "selection mismatch")
    src.require({k for k, v in rows.items() if v["options"]} == decisions.keys()
                and {k for k, v in decisions.items() if v["outcome"] in ("retained", "reworked")} == all_trials.keys()
                and sum(d["attempts"] for d in decisions.values()) == trial["attempts"], "retry accounting")
    for k, r in all_trials.items():
        old = data[k]
        obj, = r["objects"]
        src.require(r["frame"] == old["frame"] and r["track_evidence"] == old["track_evidence"]
                    and obj["target_id"] == old["objects"][0]["target_id"]
                    and obj["class"] in rows[k]["options"] and not obj["semantic_verified"]
                    and (r["image_sha256"] == old["image_sha256"]) == (decisions[k]["outcome"] == "retained"),
                    "trial ancestry")
        if k in chosen:
            current = chosen[k]
            evidence = current["context_check"]
            src.require(dict(r, context_check=evidence, image=current["image"]) == current
                        and evidence["road_semantics_verified"] is False
                        and evidence["source"] == src.PIN and evidence["context"] == receipt["context"]
                        and evidence["evidence_sha256"] == src.digest(src.package._json(rows[k])),
                        "context check mismatch")
    archive = pack(dest, pilot_dir, receipt)
    return data, rows, labels, decisions, checks, all_trials, chosen, trial, receipt, archive


def strata(record):
    from zoneinfo import ZoneInfo
    f = record["frame"]
    x, y, u, v = record["objects"][0]["source_bbox"]
    side = min(u-x, v-y)
    size = "small" if side < 48 else "medium" if side < 96 else "large"
    local = datetime.datetime.fromtimestamp(f["timestamp_ms"] / 1000, ZoneInfo("Europe/Bucharest"))
    # Time bins only. The camera's exposure and daylight are not validated by the clock.
    band = "06–18" if 6 <= local.hour < 18 else "18–22" if 18 <= local.hour < 22 else "22–06"
    return size, side, band, local.strftime("%H:%M:%S")


def write_table(path, fields, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def reference(sample, records, rows, first):
    if not sample:
        return None
    from tsr_p2_audit import compare
    old, new = (json.loads(p.read_text(encoding="utf-8-sig")) for p in sample)
    context.holdout(records, old, new)
    compare(records, rows, old)
    def check(inputs):
        matrix = Counter()
        for s in new:
            label = inputs[s["frame_id"]]["scene"]["label"]
            src.require(s["scene"] in ("built_up", "divided_fast", "other", "unclear"), "reference label")
            matrix[s["scene"], "other" if label == "open_road" else label] += 1
        return dict(comparable=sum(n for pair, n in matrix.items() if "unclear" not in pair),
                    agreed=sum(n for (a, b), n in matrix.items() if a == b != "unclear"),
                    matrix={a + "/" + b: n for (a, b), n in sorted(matrix.items())})
    return dict(sample=len(new), first=check(first), second=check(rows),
                sha256=src.file_sha(sample[1]), kind="independent_ai_visual_review")


REASONS = {
    "route_panel": "替换可能抹去路线信息", "lost_chevron": "改变弯道导向标功能", "lost_direction": "改变通行方向指示",
    "lost_speed": "原限速牌被换成其他功能", "lost_crossing": "原过街提示被移除", "different_rule": "将其他限制改为限速",
    "source_shape": "原图形状与替换不符", "inside_edit": "额外候选与编辑区相交", "high_in_town": "建成区出现高限速",
    "high_on_open_road": "普通道路出现高限速", "low_on_divided": "分隔道路出现低限速", "above_ro_band": "超出筛查范围",
    "crossing_on_divided": "分隔道路缺少过街依据", "changed_neighbor": "邻框中心有变化",
    "speed_needs_context": "限速值需路段依据", "paired_context": "原牌与场景提供支持",
    "verify_origin": "需进一步核对原牌", "uncertain_road": "道路外观待确认", "paired_speed": "可能存在其他限速牌",
    "special_zone": "需确认出入口或施工范围", "source_family": "原牌类型待确认", "source_unconfirmed": "原牌证据不足",
    "source_uncertain": "未确认原牌正面", "check_direction": "需核实行车方向", "check_hospital": "需核实医院位置",
    "check_advisory": "需核实建议速度", "check_information": "需核实服务设施", "check_lanes": "需核实车道布置",
    "check_crossing": "需核实过街设施", "check_junction": "需核实路口", "check_work_zone": "需核实施工区域",
    "check_slope": "需核实坡度", "check_slippery": "需核实湿滑风险", "check_restriction": "需核实限制条件",
    "retained": "沿用 P1", "reworked": "返工入选", "symbol_screen": "图案或改动检查未过",
    "pixel_check_failed": "像素检查未过", "defect_hint": "疑似图像缺陷", "time_group": "近邻画面已选代表",
    "locality_board": "疑似城镇入口组合牌", "colored_speed_face": "原牌为特殊底色",
    "raised_with_companion": "提速与相邻提示需联查", "raised_near_access": "分隔路低限速需联查出入口",
    "panel_edge": "组合牌边界证据不足", "no_crossing_evidence": "缺少过街依据", "raised_near_hazard": "提速与周边提示需联查",
}
STREETS = {"built_up": "建成区", "divided_fast": "分隔式道路", "open_road": "普通开放道路", "unclear": "外观待核"}
STATUS = {"hold": "疑似冲突", "review": "需要补证", "supported": "有场景支持"}


def build(args):
    dest = args.destination
    dest.mkdir(parents=True, exist_ok=True)
    if args.fetch:
        receive(dest, args.receipt)
    data, rows, labels, decisions, checks, trials, chosen, trial, receipt, archive = verify_inputs(args)
    items, table, extras = [], [], []
    stats = Counter()
    for k in sorted(data):
        rec = data[k]
        row = rows[k]
        obj = rec["objects"][0]
        grade = "selected" if k in chosen else "held" if k in trials else "failed" if k in decisions else "pending"
        attempt = decisions.get(k, {})
        reason = (checks[k]["flags"][0] if grade == "held" else attempt.get("outcome", row["reason"]))
        decision = REASONS[reason]
        size, pixels, band, local = strata(rec)
        scene = STREETS[row["scene"]["label"]]
        flags = [REASONS[code] for code in row["flags"]] or [REASONS[row["reason"]]]
        before = obj["class"]
        after = chosen[k]["objects"][0]["class"] if k in chosen else ""
        aid = row["hints"]["extra"]
        left = row["coverage"]["remaining_targets"]
        stats["RO", before, size, band, grade] += 1
        table.append([k, labels[k], "RO", local, band, before, pixels, size, scene, STATUS[row["status"]],
                      " / ".join(flags), attempt.get("attempts", 0), grade, decision, after, left, len(aid),
                      row["neighbor_overlap"], row["delta"]["max_pixels"], "待人工原标", "否"])
        for hint in aid:
            extras.append([k, labels[k], hint["target_id"], *hint["box"], hint["family"], hint["score"], "仅供复查"])
        items.append(dict(id=k, idx=labels[k], box=obj["source_bbox"], orig=before, final=after,
                          scene=scene, why=flags, kind=grade, decision=decision,
                          status=STATUS[row["status"]], left=left, hints=[o["box"] for o in aid], time=local))
    write_table(dest / "frames.csv",
                "原图SHA256 原标页序号 国家 当地时间 时段 P1素材类别 原框短边像素 尺寸 道路外观 初筛 原因 返工次数 最终分组 处理结果 专项类别 未替换候选数 补检提示数 邻框相交数 邻框最大变化像素数 原标状态 可训练".split(), table)
    write_table(dest / "additional.csv", "原图SHA256 原标页序号 提示ID 左 上 右 下 检测类别 分数 用途".split(), extras)
    write_table(dest / "strata.csv", "国家 P1类别 尺寸 时段 分组 帧数".split(),
                [list(key)+[value] for key, value in sorted(stats.items())])
    comparison = reference(args.reference, data, rows, src.read(args.evidence / "audit-v1.json")["rows"]) if args.reference else None
    summary = dict(p1=len(data), groups=Counter(r["kind"] for r in items), review=receipt, trial=trial,
                   reference=comparison, archive=archive, training_eligible=False,
                   missing_truth=len(data), supplemental=len(extras))
    src.put(dest / "summary.json", summary)
    def link(folder):
        return Path(os.path.relpath(folder, dest)).as_posix() + "/"
    payload = dict(items=items, source=link(args.tasks/"images"), prior=link(args.package),
                   selected=receipt["package"] + "/")
    raw = src.package._json(payload).decode().replace("<", "\\u003c")
    page = (CODE / "tsr_p2_review.html").read_text(encoding="utf-8").replace("__REVIEW__", raw)
    (dest / "report.html").write_text(page, encoding="utf-8")
    print(summary["groups"], archive, comparison)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("destination", "package", "tasks", "evidence", "trial"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--reference", nargs=2, type=Path)
    parser.add_argument("--receipt", default=RECEIPT)
    parser.add_argument("--fetch", action="store_true")
    build(parser.parse_args())
