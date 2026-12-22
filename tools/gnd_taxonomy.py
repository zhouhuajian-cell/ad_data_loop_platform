"""Versioned GND vocabulary. Local semantic labels and external IDs are separate."""

from pathlib import Path
from functools import lru_cache
import csv, hashlib, os

VERSION = "gnd-cn-1.0-rc1"
SOURCE = Path(__file__).resolve().parents[1] / "docs" / "gnd_cn_taxonomy.csv"
ALIASES = {
    "鱼骨线": "纵向减速标线（鱼骨线）",
    "纵向减速标线": "纵向减速标线（鱼骨线）",
    "斑马线": "人行横道线",
    "双黄实线": "黄色双实线",
    "黄实线": "黄色单实线",
}
# A pair on one boundary is different from the two sides of a driving lane.
PATTERNS = ("dash", "solid", "dash_dash", "solid_solid", "dash_solid", "solid_dash")
PAIR = {
    i + 1 + 6 * j: dict(color=color, pattern=pattern)
    for j, color in enumerate(("white", "yellow"))
    for i, pattern in enumerate(PATTERNS)
}
EXTRA = {
    "三色线": {"kind": "tricolor"},
    "纵向减速标线（鱼骨线）": {"kind": "longitudinal", "offset": 0},
    "人行横道线": {"kind": "zebra", "offset": 0},
    "停止线": {"kind": "stop", "offset": 0},
    "虚转实": {"kind": "transition", "order": "dash_to_solid"},
    "实转虚": {"kind": "transition", "order": "solid_to_dash"},
    "左分叉": {"kind": "fork", "side": "left"},
    "右分叉": {"kind": "fork", "side": "right"},
    "左汇入": {"kind": "merge", "side": "left"},
    "右汇入": {"kind": "merge", "side": "right"},
    "导流区边界": {"kind": "gore", "offset": 0},
}
for title, pattern in zip(
    ("左虚右实车道", "左实右虚车道", "双侧实线车道", "双侧虚线车道"),
    ("dash_solid", "solid_dash", "solid_solid", "dash_dash"),
):
    EXTRA[title] = dict(kind="corridor", pattern=pattern, offset=0)


def recipe(code, label):
    if code in PAIR:
        p = PAIR[code]
        if "_" in p["pattern"]:
            return dict(kind="paired", **p)
        return dict(kind=p["pattern"], color=p["color"])
    return EXTRA.get(label)


@lru_cache(maxsize=1)
def catalog():
    rows = []
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            label = row["检索项"]
            code = int(row["OpenLane类别ID"] or 0) or None
            preset = recipe(code, label)
            rows.append(
                dict(
                    key="cn_" + hashlib.sha256(label.encode()).hexdigest()[:16],
                    name=label,
                    group=row["类别组"],
                    rule=row["证据与判别重点"],
                    reference=row["依据或设计来源"],
                    openlane=code,
                    preset=preset,
                    trial=bool(
                        code in PAIR
                        or label in EXTRA
                        and EXTRA[label]["kind"] != "corridor"
                    ),
                )
            )
    if len({r["key"] for r in rows}) != len(rows) or {
        r["openlane"] for r in rows if r["openlane"]
    } != set(PAIR) | {20, 21}:
        raise ValueError("invalid taxonomy")
    return {r["name"]: r for r in rows}


def identity(label):
    entry = catalog().get(ALIASES.get(label, label))
    if entry:
        return dict(
            version=VERSION,
            key=entry["key"],
            name=entry["name"],
            openlane=entry["openlane"],
        )
    return None


def description(s):
    k = s["kind"]
    if k == "double_yellow":
        k = "paired"
        s = dict(s, color="yellow", pattern="solid_solid")
    if k in ("solid", "dash", "paired"):
        pattern = s["pattern"] if k == "paired" else k
        code = next(
            (
                i
                for i, p in PAIR.items()
                if p == dict(color=s["color"], pattern=pattern)
            ),
            None,
        )
        return next(
            (
                identity(r["name"])
                for r in catalog().values()
                if code and r["openlane"] == code
            ),
            None,
        )
    for name, preset in EXTRA.items():
        if preset["kind"] == k and all(
            s[key] == value for key, value in preset.items() if key != "offset"
        ):
            return identity(name)
    return None


def capabilities():
    active = bool(
        os.getenv("UE5_GND_TRIAL") == "1"
        and all(
            Path(os.getenv(k, "")).is_file()
            for k in ("UE5_LANE_FORK_WEIGHTS", "UE5_GND_PALETTE", "UE5_GND_HEADS")
        )
    )
    return dict(
        version=VERSION,
        items=[dict(r, enabled=active and r["trial"]) for r in catalog().values()],
    )
