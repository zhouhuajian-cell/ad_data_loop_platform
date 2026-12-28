"""Select the 570 loose detections with a prespecified 198-box primary subset."""
from pathlib import Path
import json
import sys
from ro_shape_join import join


def select(rows, fits, trials):
    stats = join(rows, fits, trials)["loose"]
    if (stats["screen"]["boxes"], stats["unique"]["frames"], stats["unique"]["boxes"]) != (570,190,198):
        raise ValueError("unexpected input snapshot")
    passes = {}
    for trial in trials:
        if trial["stage"] == "pixel":
            passes.setdefault((trial["sha"],tuple(trial["box"])),set()).add(trial["shape"])
    src = {r["sha"]:r for r in rows}
    if len(src) != len(rows):
        raise ValueError("duplicate frame")
    result = []
    for f in fits:
        shape = f["loose"]
        if shape == "unknown":
            continue
        sha = f["sha"]
        r = src[sha]
        labels = passes.get((sha,tuple(f["box"])),set())
        result.append(dict(index=len(result),sha=sha,group=r["group"],path=r["path"],
                           box=f["box"],all_boxes=r["all_boxes"],shape=shape,
                           primary=labels=={shape}, pixel=shape in labels))
    return result


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    selected = select(*(json.loads((folder/(n+".json")).read_bytes()) for n in ("subset","fit","render")))
    with (folder/"replay570.json").open("x",encoding="utf8") as out:
        json.dump(selected,out)
    print(len(selected),sum(r["primary"] for r in selected))
