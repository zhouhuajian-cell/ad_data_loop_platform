"""Stage a validated TSR task for the production task center, as prelabels only."""

import argparse
import hashlib
import json
import re
import shutil
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf8")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage(review, audit, xml, output, job):
    if not re.fullmatch(r"[A-Z]{2}_[A-Za-z0-9_]+", job):
        raise ValueError(job)
    spec = read(review / "dataset.json")
    qc = read(audit / "audit.json")
    rows = read(xml / "index.json")
    meta = read(xml / "summary.json")
    quotas = {c["class"]: c["quota"] for c in spec["classes"]}
    if (
        not quotas or len(quotas)!=len(spec["classes"]) or not job.startswith(spec["country"]+"_")
        or any(type(v) is not int or v<1 for v in quotas.values())
        or qc["faults"]
        or meta["errors"]
        or meta["frames"] != len(rows)
        or len(rows) != qc["frames"]
        or meta["targets"] != qc["targets"]
        or qc["targets"] <= 0
    ):
        raise ValueError("TSR prelabel checks failed")
    output.mkdir(exist_ok=False)
    for part in ["annotations", "prelabels"]:
        (output / part).mkdir()
    counts = Counter()
    for row in rows:
        name = row["image"]
        if not re.fullmatch("[a-f0-9]{64}_composed.jpg", name):
            raise ValueError(name)
        key = name.split("_")[0]
        ann = read(review / "annotations" / (key + ".json"))
        fn = row["xml"]
        if (
            ann["image"] != name
            or Path(fn).name != fn
            or fn != Path(ann["source_path"]).with_suffix(".xml").name
            or (output / "prelabels" / fn).exists()
            or (output / name).exists()
        ):
            raise ValueError(fn)
        nodes = ET.parse(xml / fn).findall("LabelInfo/TrafficSign/Object")
        targets = ann["objects"]
        real_bf = int(row.get("real_backfilled") or 0)
        if (
            len(targets) != row["targets"]
            or len(nodes) != len(targets) + row["retained"] + real_bf
        ):
            raise ValueError(fn)
        synth_nodes = [n for n in nodes if n.get("isVirtualScene") == "true"][-len(targets):]
        for n, o in zip(synth_nodes, targets):
            if (
                n.get("isVirtualScene") != "true"
                or n.get("semanticClass") != o["class"]
            ):
                raise ValueError(fn)
            counts[o["class"]] += 1
        shutil.copyfile(review / name, output / name)
        shutil.copyfile(xml / fn, output / "prelabels" / fn)
        ann.update(
            tsr_prelabel=dict(
                status=row["status"],
                matched=row["matched"],
                added=row["added"],
                sha256=digest(output / "prelabels" / fn),
                image_sha256=digest(output / name),
            ),
            training_eligible=False,
            label_completeness=row["status"],
        )
        write(output / "annotations" / (key + ".json"), ann)
    actual_targets = sum(counts.values())
    if actual_targets != qc["targets"]:
        raise ValueError(counts)
    n = len(rows)
    planned_targets = sum(quotas.values())
    quota_gap = max(0, planned_targets - actual_targets)
    summary = dict(
        module="TSR",
        job=job,
        country=spec["country"],
        frames=n,
        targets=actual_targets,
        targets_planned=planned_targets,
        targets_actual=actual_targets,
        quota_gap=quota_gap,
        created=time.time(),
        source=spec["country"]+" · TSR · XML 预标注（待复核）",
        dataset=spec["dataset_id"],
        version=spec["revision"].split()[-1],
        renderer=spec["revision"],
        complete=(counts == quotas),
        training_eligible=False,
        xml_status=meta["states"],
        auto_qc_rate=qc["auto_qc_rate"],
        tsr_prelabel_schema=1,
    )
    write(output / "dataset.json", spec)
    write(output / "distribution_stats.json", dict(summary, by_class=counts))
    write(output / "summary.json", summary)
    write(output / "task.json", summary)
    write(
        output / "progress.json",
        dict(summary, phase="done", ok=n, total=n, done=n, fail=0),
    )
    for p in [audit / "audit.json", xml / "index.json", xml / "summary.json"]:
        shutil.copyfile(p, output / "prelabels" / p.name)
    print(summary)


def main():
    p = argparse.ArgumentParser()
    for k in ("review", "audit", "xml", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("job")
    stage(**vars(p.parse_args()))

if __name__=="__main__": main()
