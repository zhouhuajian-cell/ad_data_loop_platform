"""Run preparation, training, offline acceptance and candidate packaging without activation."""
from pathlib import Path
import subprocess
import sys
import time
import json
import os
from tsr_country import digest, Release, PRIORITY

root=Path.cwd()


def run(file,*args):
    print("starting",file,*args,flush=True)
    with open(file+".log","ab") as log:
        subprocess.run([sys.executable,"-Bu",file+".py",*args],stdout=log,stderr=log,check=True)


def wait(path,unit):
    while not Path(path).is_file():
        if subprocess.run(["systemctl","is-active","--quiet",unit]).returncode:
            if not Path(path).is_file():
                raise RuntimeError("missing "+path)
        time.sleep(5)


def pipeline():
    wait("copies.jsonl","tsr-v3-stage")
    if not Path("prepared.json").exists():
        run("tsr_v3_prepare")
    wait("v2.json","tsr-v3-baseline")
    if not Path("probe-ok.json").exists():
        raise RuntimeError("GPU probe required")
    if not Path("trained.json").exists():
        run("tsr_v3_train_candidate")
    run("tsr_v3_eval_candidate","candidate")
    from tsr_package import package
    frozen=next((root/"smoke-assets").glob("*/manifest.json"))
    if digest(frozen)!="c9b4fa2f89cb07006ebb12bc4f3b32cea2ab9a7c4142ab2c5845562b05182995":
        raise RuntimeError("reference assets changed")
    ref=json.loads(frozen.read_bytes())
    files={cc:str(frozen.parent/route["head"]["file"]) for cc,route in ref["routes"].items()}
    files.update({k:str(frozen.parent/doc["file"]) for k,doc in ref["detectors"].items()})
    source=root/"package-inputs.json"
    source.write_text(json.dumps(files))
    manifest=package(root/"releases",Path("/data/models"),Path("/data/tsr_library_v3"),
                     Path("/opt/ad_mining/tsr_sign.pt"),root/"taxonomy_35.json",sources=source,
                     countries=sorted(set(PRIORITY)-{"CN"}),v3_run=root)
    release=Release(manifest,digest(manifest),evaluation=True)
    for cc in files.keys() & set(PRIORITY):
        if release.detector(cc)[1]!=json.loads((root/"trained.json").read_bytes())["sha"]:
            raise ValueError("route mismatch")
    print("Candidate only",manifest,flush=True)


if __name__=="__main__":
    pipeline()
