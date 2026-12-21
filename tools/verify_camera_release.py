"""Check exported camera packages and disjoint splits before external handoff."""
import json
import argparse
from pathlib import Path
from task_provenance import hash_file


def verify(inputs):
    seen={}
    totals={}
    for split,manifest in inputs:
        root=manifest.resolve().parent
        d=json.loads(manifest.read_bytes())
        if not (d["complete"] and d["training_eligible"] and d["quality"]["pixel_readback"]):
            raise ValueError("camera acceptance missing")
        files={i["path"]:i for i in d["payload_files"]}
        if "pixel_audit.json" not in files or len(files)!=len(d["payload_files"]):
            raise ValueError("bad file list")
        if set(files)!={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() and p!=manifest.resolve()}:
            raise ValueError("unexpected or missing files")
        for name,item in files.items():
            path=(root/name).resolve()
            if root not in path.parents or path.stat().st_size!=item["size"] or hash_file(str(path))["sha256"]!=item["sha256"]:
                raise ValueError("changed file: "+name)
        pixels=json.loads((root/"pixel_audit.json").read_bytes())["frames"]
        if not pixels or len(pixels)!=d["frames_exported"] or [p["frame"] for p in pixels]!=[r["frame"] for r in d["frames"]]:
            raise ValueError("missing frame audit")
        keys=[("pixels",p["source_pixels_sha256"]) for p in pixels]
        keys.extend(("clip",c["clip_uid"]) for c in d.get("clips",[]) if c.get("clip_uid"))
        if d["module"] in ("obj","gnd"):
            keys.append(("sequence",d["provenance"]["source_path"]))
        for key in keys:
            if seen.setdefault(key,split)!=split:
                raise ValueError("split leakage: "+key[0])
        totals[split]=totals.get(split,0)+len(pixels)
    return totals


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("packages",nargs="+",help="split=/path/export_manifest.json")
    args=parser.parse_args()
    print(json.dumps(verify([(s,Path(p)) for s,p in (a.split("=",1) for a in args.packages)])))
