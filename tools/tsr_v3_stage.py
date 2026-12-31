"""Copy only paired ground truth inputs. Never edit or follow links out of the source tree."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import os
import shutil
import sys
import time


def stage(root, out, inventory):
    root = root.resolve()
    def copy(xml):
        rel = xml.relative_to(root)
        if xml.name.lower() == 'context.xml':
            return None
        hashes = []
        for src in (xml, xml.with_suffix('.jpg')):
            if root not in src.resolve().parents:
                raise ValueError(src)
            target = out / "raw" / src.relative_to(root)
            target.parent.mkdir(exist_ok=True,parents=True)
            for retry in range(4):
                try:
                    if target.is_file():
                        raw = target.read_bytes()
                    else:
                        raw = src.read_bytes()
                        if not raw or len(raw) != src.stat().st_size:
                            raise OSError("incomplete file")
                        tmp = target.with_suffix(target.suffix+'.partial')
                        tmp.write_bytes(raw)
                        os.replace(tmp,target)
                    hashes.append(hashlib.sha256(raw).hexdigest())
                    break
                except OSError:
                    if retry == 3:
                        raise
                    time.sleep(1+retry)
        return [str(rel), *hashes]

    if shutil.disk_usage(out).free < 180*1024**3:
        raise ValueError("SSD space")
    with ThreadPoolExecutor(12) as pool, (out/"copies.tmp").open("w") as dest:
        for entry in inventory["inputs"]:
            if entry["simulation"] or "pre-label" in entry["batch"].lower():
                continue
            batch = root / entry["batch"]
            count = 0
            for record in pool.map(copy,sorted(batch.rglob("*.xml"))):
                if record:
                    print(json.dumps(record),file=dest)
                    count += 1
                    if count%500 == 0:
                        dest.flush()
            print(batch.name,count,flush=True)
            if count != entry["counts"]["pairs"]:
                raise ValueError("inventory drift")
    os.replace(out/"copies.tmp",out/"copies.jsonl")


if __name__ == "__main__":
    stage(Path(sys.argv[1]),Path.cwd(),json.loads(Path("audit-overseas.json").read_bytes()))
