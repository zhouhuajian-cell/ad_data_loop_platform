"""Summarize GND trials without averaging incompatible denominators."""

from pathlib import Path
import json

CN = {
    "white_solid": "白实线",
    "white_dash": "白虚线",
    "yellow_solid": "黄实线",
    "yellow_dash": "黄虚线",
    "crosswalk": "人行横道",
    "stop": "停止线",
    "longitudinal": "纵向减速标线",
    "gore": "导流区",
    "diverge": "分叉点",
    "converge": "汇入点",
    "transition": "虚实变化点",
    "solid_any_color": "实线（不限颜色）",
    "dash_any_color": "虚线（不限颜色）",
}


def fmt(value):
    return "—" if value is None else f"{value:.1%}"


def section(title, result, names):
    rows = result["reports"]
    if len(names) != len(rows):
        raise ValueError("mismatched model list")
    lines = [
        "## " + title,
        "",
        f'可评分 {result["scoreable"]:,} 帧。每格按 P / R 排列，最后一列为末版 TP / FP / FN。',
        "",
        "| 类型 | " + " | ".join(names) + " | 末版计数 |",
        "|---|" + "---:|" * (len(names) + 1),
    ]
    for key, label in CN.items():
        if key not in rows[-1]:
            continue
        metrics = [row[key] for row in rows]
        cells = [fmt(r["precision"]) + " / " + fmt(r["recall"]) for r in metrics]
        counts = " / ".join(str(metrics[-1][k]) for k in ("tp", "fp", "fn"))
        lines.append("| " + " | ".join([label, *cells, counts]) + " |")
    return "\n".join(lines)


def report(folder):
    root = Path(folder)
    blocks = [
        "# GND 标线独立原图验证",
        "**仅供评估。** 每类精确率和召回率均需达到 85%。破折号表示分母为零，不能用于判定通过。帧命中、掩码位置和点匹配分别统计，不作平均。",
    ]
    items = [
        (
            "compare52.json",
            "Maxieye · 两包 · 1,017 帧 · 线型网格",
            ["原定位模型", "RC52"],
        ),
        (
            "blind52.json",
            "Maxieye · 另留一包 · 792 帧 · 线型网格",
            ["原定位模型", "RC52"],
        ),
        (
            "mx51.jsonl.grid.json",
            "Maxieye · 同一批 1,017 帧 · 语义分支网格",
            ["RC46", "RC51"],
        ),
        (
            "bt51.jsonl.metrics.json",
            "Bytetree · 四包 · 5,326 帧 · 帧级命中",
            ["RC46", "RC51"],
        ),
        ("points51.json", "Bytetree · 四包 · 节点一对一匹配", ["RC46", "RC51"]),
        (
            "bt53.jsonl.metrics.json",
            "Bytetree · 另留一包 · 2,240 帧 · 帧级命中",
            ["RC46", "RC51", "RC53"],
        ),
        (
            "nodes53.json",
            "Bytetree · 另留一包 · 节点一对一匹配",
            ["RC46", "RC51", "RC53", "RC53 结构复核"],
        ),
    ]
    for file, title, names in items:
        path = root / file
        if path.is_file():
            blocks.append(
                section(title, json.loads(path.read_text(encoding="utf-8")), names)
            )
        else:
            blocks.append("## " + title + "\n\n尚无完整报告。")
    base = root / "bt53.jsonl.candidates.json"
    extra = root / "mix54.json"
    if base.is_file() and extra.is_file():
        result = json.loads(base.read_text(encoding="utf-8"))
        trial = json.loads(extra.read_text(encoding="utf-8"))
        if (
            result["scoreable"] != trial["scoreable"]
            or result["frames"] != trial["frames"]
        ):
            raise ValueError("candidate coverage mismatch")
        result["reports"].extend(trial["reports"])
        blocks.append(
            section(
                "Bytetree · 同一包 2,240 帧 · 完整候选集",
                result,
                ["RC53 结构筛选", "RC54 含补充候选"],
            )
        )
        blocks.append(
            "RC54 在查看 RC53 的结果后针对漏检进行调整。这张表为同包回放，不计入新的盲测。补充条件要求本帧和前后帧都有同类位置证据，且本帧另一模型也命中。左右方向及单双线不从弱证据推断。黄实线包含双黄实线中的实线属性，不能据此推算双黄线识别率。"
        )
    if (root / "blind54.pr.json").exists():
        blocks.append(
            section(
                "Bytetree · 新路线 2,690 帧 · RC54 完整候选集",
                json.loads((root / "blind54.pr.json").read_text(encoding="utf-8")),
                ["RC54"],
            )
        )
    if (root / "blind54.nodes.json").exists():
        blocks.append(
            section(
                "Bytetree · 新路线 2,690 帧 · 节点一对一匹配",
                json.loads((root / "blind54.nodes.json").read_text(encoding="utf-8")),
                ["RC46", "RC51", "RC53", "RC54 含补充候选"],
            )
        )
    blocks.extend(
        [
            "## 口径和局限",
            "原图推理与真值评分分开进行。训练包和验证包按采集目录排除交叉。Maxieye 将有效道路区域映射到 128 × 36 网格，逐格对比实线和虚线。Bytetree 仅对原图尺寸、位姿时间和投影有效的帧评分。帧级匹配只要求存在匹配目标，不能证明整条标线轮廓正确。",
            "节点按同类别一对一匹配，容差为输出网格的 3 个单元。点位正确不能证明分支方向、角度和前后继连接正确。三色线、夜间双黄线、大角度分叉、磨损及远距离分层、左右虚实组合及拓扑边缺少完整独立真值，均未通过验收。",
        ]
    )
    return "\n\n".join(blocks) + "\n"


if __name__ == "__main__":
    import sys

    print(report(sys.argv[1]))
