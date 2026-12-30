"""Offline triangle recovery, restricted to the pinned SignNet 2M training split."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import importlib.util
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

RUN = Path("/data/models/tsr_sign_global/runs")
OUT = Path("/data/avsynth/experiments/tsr-v32-20261230/geom")
S = RUN / "rc12_small_20261229"
RAW = RUN / "v3-ro-20261226/raw"
PINS = {
    S/"sign-data/train.jsonl": "1fd66891b63eacd17c6aa8f6b33ab6908d6721eea885e8f96c64bc482afb6ea5",
    S/"sign/cache/train.json": "77c2978db31a35c12dcf6ba58b7d6190a5bc222aa11640b8ee08c552d9e2d527",
    S/"sign-data/rc12_sign_data.py": "24ac38c737f28b9fc851e71e1c037d6f8c3a87f02728065481e88db24830ec06",
    S/"sign/code/rc12_signnet.py": "52dbc9b4eae73a17a017bad1c6827de2cbf7cbbd5bf0d05680865e71f81e6839",
    RUN/"tsr-recovery-rc8-20261227/gt02/ledger.jsonl": "a3dfc7cfc47bc7e64c9a0b5d9394008a32c814d912015bb817ffee581f0c19c8",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def local(path):
    if path.resolve(strict=True) != path or path.stat().st_dev != RUN.stat().st_dev:
        raise ValueError("invalid archive path")
    return path


def verified(path, expected):
    data = local(path).read_bytes()
    if digest(data) != expected:
        raise ValueError("snapshot mismatch: "+path.name)
    return data


def module(name, path):
    verified(path, PINS[path])
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def triangle(attrs, width, height):
    points = [[float(attrs[f"edgePts0{i}{key}"]) for key in "XY"] for i in range(3)]
    if not all(math.isfinite(x) and math.isfinite(y) and 0 <= x <= width and 0 <= y <= height
               for x, y in points):
        raise ValueError("invalid triangle coordinates")
    (x, y), (u, v), (r, b) = points
    if abs((u-x)*(b-y) - (r-x)*(v-y)) <= 1e-6:
        raise ValueError("zero area")
    xs, ys = zip(*points)
    box = [min(xs), min(ys), max(xs), max(ys)]
    p, q, t = sorted(points, key=lambda z: z[1])
    h = box[3]-box[1]
    if q[1]-p[1] >= .62*h and min(q[0], t[0]) < p[0] < max(q[0], t[0]):
        direction = "up"
        points = [p, max(q, t), min(q, t)]
    elif t[1]-q[1] >= .62*h and min(p[0], q[0]) < t[0] < max(p[0], q[0]):
        direction = "down"
        points = [t, min(p, q), max(p, q)]
    else:
        direction = "other"
    return box, points, direction


def is_2m(value):
    return bool(re.search(r"(?i)(?<![a-z0-9])2m(?![a-z0-9])", value)) and "8m" not in value.lower()


def process(pair):
    record, items = pair
    path = RAW / record["path"]
    width, height = record["size"]
    xml = verified(path.with_suffix(".xml"), record["xml_sha"])
    if b'TRIANGLE' not in xml.upper():
        return [], Counter()
    by_box = {tuple(item["box"])+(item["code"], item["number"]): i for i, item in items}
    taken, result, skipped = set(), [], Counter()
    for obj in ET.fromstring(xml).findall(".//TrafficSign/Object"):
        a = obj.attrib
        if a.get("shape", "").upper() != "TRIANGLE" or a.get("labelType") != "POS" or a.get("isVirtualScene") != "false":
            continue
        code = mapper.map_xml_object_to_class(a)
        number = mapper.reading(a, code)
        old = [float(a[f"edgePts0{i}{axis}"]) for i in (0, 1) for axis in "XY"]
        index = by_box.get(tuple(old)+(code, number))
        if index is None or index in taken:
            skipped["no_unique_old_index"] += 1
            continue
        try:
            box, points, direction = triangle(a, width, height)
        except (ValueError, KeyError):
            skipped["invalid_geometry"] += 1
            continue
        taken.add(index)
        clear = a.get("definition") == "obvious" and a.get("isCovered") == "Level0"
        front = a.get("firstAttribute", "").upper() not in ("", "OTHER", "UNKNOWN", "BACK")
        result.append(dict(path=str(path), sha=record["sha"], xml_sha=record["xml_sha"],
                           country=record["country"], group=str(Path(record["path"]).parent),
                           code=code, number=number, box=box, old_box=old, index=index,
                           points=points, shape="TRIANGLE", orientation=direction,
                           width=width, height=height, definition=a.get("definition"),
                           isCovered=a.get("isCovered"), clear=clear, front=front,
                           clear_front=clear and front, light=record.get("light")))
    if result:
        image = cv2.imdecode(np.frombuffer(verified(path, record["sha"]), np.uint8), 1)
        if image is None or list(image.shape[1::-1]) != [width, height]:
            raise ValueError("source size")
        for item in result:
            if not np.array_equal(sign.crop(image, item["old_box"]), cache[item["index"]]):
                raise ValueError("train.npy index mismatch")
    return result, skipped


def write(name, value):
    p=OUT / (name+".part")
    with p.open("x") as f:
        f.write(value)
    p.replace(OUT/name)


def prepare():
    global mapper, sign, np, cv2, cache
    import cv2
    import numpy as np
    cv2.setNumThreads(1)
    mapper = module("mapping", S/"sign-data/rc12_sign_data.py")
    sign = module("signnet", S/"sign/code/rc12_signnet.py")
    rows = [json.loads(x) for x in verified(S/"sign-data/train.jsonl",PINS[S/"sign-data/train.jsonl"]).splitlines()]
    labels = json.loads(verified(S/"sign/cache/train.json",PINS[S/"sign/cache/train.json"]))
    cache = np.load(local(S/"sign/cache/train.npy"),mmap_mode="r",allow_pickle=False)
    if len(rows) != len(labels) or len(rows) != len(cache):
        raise ValueError("cache length")
    groups = defaultdict(list)
    for i, (item, label) in enumerate(zip(rows, labels)):
        if any(item[k]!=v for k,v in label.items()):
            raise ValueError("cache order")
        groups[item["sha"]].append((i,item))
    del labels
    ledger = RUN/"tsr-recovery-rc8-20261227/gt02/ledger.jsonl"
    tasks = defaultdict(list)
    for line in verified(ledger, PINS[ledger]).splitlines():
        r = json.loads(line)
        if r["sha"] not in groups:
            continue
        if r["status"]!="train" or not is_2m(r["path"]):
            raise ValueError("unexpected split or camera")
        entries = groups.pop(r["sha"])
        path = RAW/r["path"]
        if RAW not in path.parents or ".." in path.parts or any(
            item["country"]!=r["country"] or item["path"]!=str(path)
            or item["group"]!=str(Path(r["path"]).parent) for _,item in entries):
            raise ValueError("source alignment")
        tasks[r["country"]].append((r,entries))
    if groups:
        raise ValueError("source missing")
    output, all_skipped = [], Counter()
    with ThreadPoolExecutor(6) as pool:
        for country in sorted(tasks, key=lambda k: (k not in ("AT","CZ"),k)):
            stats=Counter()
            for rows,skipped in pool.map(process,tasks[country]):
                output.extend(rows)
                all_skipped.update(skipped)
                for row in rows:
                    stats["total"]+=1
                    if row["orientation"]=="up" and row["clear_front"] and row["code"]!="Other":
                        stats["clear"]+=1
                        x,y,u,v=row["box"]
                        if min(u-x,v-y)>=24:
                            stats["clear24"]+=1
            print(country,stats,flush=True)
            if country=="CZ":
                write("atcz.jsonl","".join(json.dumps(r)+"\n" for r in output))
    write("sources.jsonl","".join(json.dumps(r)+"\n" for r in output))
    print("done",len(output),all_skipped,flush=True)


if __name__=="__main__":
    if Path.cwd()!=OUT or local(OUT)!=OUT or os.environ.get("CUDA_VISIBLE_DEVICES")!="-1":
        raise RuntimeError("isolated local CPU only")
    prepare()
