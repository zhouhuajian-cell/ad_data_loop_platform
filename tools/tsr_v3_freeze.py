"""Freeze country holdouts before training. RO is never sampled by training."""
from pathlib import Path
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

COUNTRIES = "AT BR CZ DE ID RU SK TH RO".split()


def freeze(root, archive, out):
    from PIL import Image
    import io
    dirs = {t.name.split("_")[0]: t for t in (root/"mtsd_by_country").iterdir()}
    seen = {t.stem[9:] for name in ("tsr7_v3","tsr7_v4","tsr_yolo")
            for split in ("train","val") for t in (archive/name/"images"/split).glob("mtsdfull_*")}
    records, hashes = {}, set()

    def fetch(path):
        key = path.stem
        ann = root/"mtsd_fully"/"annotations"/key[0]/(key+".json")
        if not ann.is_file():
            return
        raw = path.read_bytes()
        doc = json.loads(ann.read_bytes())
        if doc.get("ispano"):
            return
        with Image.open(io.BytesIO(raw)) as im:
            if im.size != (doc["width"],doc["height"]):
                raise ValueError(key)
            im.verify()
        digest = hashlib.sha256(raw).hexdigest()
        dst = out/(digest+".jpg")
        dst.write_bytes(raw)
        objects = [dict(code=obj["label"],box=[obj["bbox"][f] for f in ("xmin","ymin","xmax","ymax")])
                   for obj in doc["objects"]]
        return dict(sha=digest, key=key, objects=objects)

    out.mkdir(exist_ok=True)
    if (out/"test.json").exists():
        raise ValueError("holdout already frozen")
    for cc in COUNTRIES:
        choices = sorted((f for f in dirs[cc].glob("*.jpg") if f.stem not in seen),
                         key=lambda f: hashlib.sha256(f.stem.encode()).digest())
        rows = records[cc] = []
        with ThreadPoolExecutor(4) as pool:
            for row in pool.map(fetch, choices):
                if row and row["sha"] not in hashes:
                    hashes.add(row["sha"])
                    rows.append(row)
        print(cc,len(rows),sum(len(r["objects"]) for r in rows),flush=True)
        if not rows:
            raise ValueError("no test rows for "+cc)
    (out/"pending").write_text(json.dumps(records))
    os.replace(out/"pending",out/"test.json")


if __name__ == "__main__":
    freeze(Path(sys.argv[1]),Path("/opt/datasets"),Path("holdout-all"))
