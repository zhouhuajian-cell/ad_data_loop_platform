"""Join private JPEG95 replay results by cohort, shape, frame and source box."""
from pathlib import Path
import json
import sys
from statistics import median


def summarize(folder):
    def read(name, expected=None):
        rows = json.loads((folder / (name + ".json")).read_bytes())
        data = {r["index"]: r for r in rows}
        if len(data) != len(rows) or (expected is not None and data.keys() != expected):
            raise ValueError("incomplete or duplicate entries in " + name)
        if expected is not None:
            for i, r in data.items():
                if any(r[k] != manifest[i][k] for k in ("sha", "box", "shape")):
                    raise ValueError("misaligned record in " + name)
        return data

    manifest = read("replay570")
    all_ids = set(range(570))
    primary = {i for i, r in manifest.items() if r["primary"]}
    if manifest.keys() != all_ids or len(primary) != 198:
        raise ValueError("wrong snapshot")
    visual = read("visual", primary)
    multi = read("multi", all_ids)
    study = read("pixel-study", all_ids)

    def frames(ids):
        return {manifest[i]["sha"] for i in ids}

    def counts(ids):
        return {"boxes": len(ids), "frames": len(frames(ids))}

    clear = {i for i, r in visual.items()
             if r["frontal"] is True and r["occlusion_suspected"] is False}
    fixed = {i for i, r in multi.items() if r["attempts"][0]["stage"] == "pixel"}
    chosen = {i for i, r in multi.items() if r["best"] is not None
              and r["attempts"][r["best"]]["stage"] == "pixel"}
    base = {i for i, r in study.items() if r.get("base", {}).get("ok")}
    corrected = {i for i, r in study.items() if r.get("final", {}).get("ok")}
    trimmed = [study[i]["trimmed"] for i in corrected - base]
    out = dict(primary=counts(primary), visual_clear=counts(clear),
               visual_review=counts(primary - clear), multi_fixed=counts(fixed),
               multi_best=counts(chosen), pixel_fixed=counts(base), pixel_new=counts(corrected),
               union=counts(chosen | corrected), baseline_diff=counts(fixed ^ base),
               only_corrected_frames=len(frames(corrected) - frames(chosen)),
               shared_additional_frames=len((frames(chosen)-frames(fixed)) &
                                            (frames(corrected)-frames(base))),
               trimmed_pixels=[min(trimmed),median(trimmed),max(trimmed)] if trimmed else [])
    for name in ("jpeg-model", "jpeg-platform"):
        data = read(name, primary)
        passed = {i for i,r in data.items() if r["status"] == "passed" and r["pixel"]}
        rc = {i for i,r in data.items() if r["rc10m"]}
        joint = passed & rc
        if joint != {i for i,r in data.items() if r["joint"]}:
            raise ValueError("inconsistent joint status")
        out[name] = dict(qc=counts(passed), rc=counts(rc), joint=counts(joint),
                         clear_joint=counts(joint & clear),
                         review_only_frames=len(frames(joint) - frames(joint & clear)))
    return out


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
