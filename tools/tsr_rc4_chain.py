"""Run GT training and paired replays after the independent local preparation jobs.

No activation step. A successful chain still needs complete human and delivery evidence.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from tsr_country import checked, digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS


def phase(root,name,**extra):
    row=dict(phase=name,time=time.time(),validation_only=True,approved=[],**extra)
    with tempfile.NamedTemporaryFile(dir=root,mode="w",delete=False) as f:
        json.dump(row,f,ensure_ascii=False,indent=2)
    Path(f.name).replace(root/"status.json")
    print(name,flush=True)


def wait_for(file,unit):
    if not unit.replace("-","").isalnum():
        raise ValueError("invalid unit")
    while True:
        state=subprocess.check_output(["systemctl","show",unit,"-p","ActiveState","--value"],
                                      text=True,timeout=20).strip()
        if state not in ("active","activating","deactivating"):
            if not file.is_file() or state=="failed":
                raise RuntimeError(f"{unit} ended without verified completion")
            return json.loads(file.read_bytes())
        time.sleep(20)


def execute(root,scripts,v,manifest,dataset,cache,preparation,extraction):
    folder=Path(__file__).resolve().parent
    def script(key):
        if key=="tsr_rc4_replay" and not (folder/(key+".py")).is_file():
            return folder.parent/"tests"/(key+".py")
        return folder/(key+".py")
    def run(key,*args,cpu=False):
        f=script(key)
        if digest(f)!=scripts[key]:
            raise ValueError("worker source changed")
        env=os.environ.copy()
        if cpu:
            env["CUDA_VISIBLE_DEVICES"]=""
        with (root/(key+".log")).open("xb") as log:
            return subprocess.Popen([sys.executable,"-Bu",str(f),*map(str,args)],cwd=root,env=env,
                                    stdout=log,stderr=subprocess.STDOUT)
    def result(child,name):
        if child.wait():
            raise RuntimeError(name+" failed, see local log")
    phase(root,"preparing")
    prepared=wait_for(dataset/"prepare.json",preparation)
    if prepared["pins"]!=PINS or prepared["pilot_per_country"] or prepared["selected"]!=57786:
        raise ValueError("unexpected GT split")
    phase(root,"extracting",dataset=prepared["counts"])
    meta=wait_for(cache/"cache.json",extraction)
    if (not meta["complete"] or meta["limited"] or meta["pins"]!=PINS or meta["frames"]!=57786
            or meta["release"]!=manifest.parent.name or digest(manifest)!=manifest.parent.name):
        raise ValueError("incomplete feature job")
    tax=checked(manifest.parent,json.loads(manifest.read_bytes())["taxonomy"])
    phase(root,"fit",samples=prepared["counts"],gt_crops=meta["rows"])
    # Independent CPU heads. Only one subprocess uses the GPU at any time.
    heads=run("tsr_rc4_heads",cache,tax,root/"heads",cpu=True)
    try:
        result(run("tsr_rc4_fit_full",v,dataset,root/"detector"),"detector")
        phase(root,"detector_replay")
        result(run("tsr_rc4_replay",v,root/"detector",root/"external"),"external detector replay")
    finally:
        result(heads,"fine heads")
    replay=json.loads((root/"external/paired.json").read_bytes())
    table=json.loads((root/"heads/report.json").read_bytes())
    if replay["test"]!=PINS["holdout-all/test.json"] or table["cache_sha256"]!=digest(cache/"cache.json"):
        raise ValueError("evaluation identity mismatch")
    misses={}
    for cc,item in replay["countries"].items():
        misses[cc]={name:[f"{field}.{axis}" for field in ("frame","iou50") for axis in ("p","r")
                          if (branch[field][axis] or 0)<=.90] for name,branch in item.items()}
    phase(root,"review_required",below_target=misses,missing_validation=table["missing_validation"],
          reason="offline diagnostics only, no independent 35-class or delivery approval",
          hashes={str(i):digest(root/i) for i in ("heads/report.json","external/paired.json","detector/trained.json")})


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for k in ("v3","manifest","dataset","cache","output"):
        cli.add_argument(k,type=Path)
    cli.add_argument("--preparation",required=True)
    cli.add_argument("--extraction",required=True)
    args=cli.parse_args()
    if args.output.name in ("",".",".."):
        raise ValueError("fresh output required")
    root=local_root(args.output.parent)/args.output.name
    root.mkdir()
    local_root(root)
    folder=Path(__file__).resolve().parent
    scripts={}
    for key in ("tsr_rc4_fit_full","tsr_rc4_replay","tsr_rc4_heads"):
        file=folder/(key+".py")
        if key=="tsr_rc4_replay" and not file.is_file():
            file=folder.parent/"tests"/file.name
        scripts[key]=digest(file)
    (root/"scripts.json").write_text(json.dumps(scripts,indent=2))
    try:
        execute(root,scripts,local_root(args.v3),args.manifest.resolve(strict=True),
                local_root(args.dataset),local_root(args.cache),args.preparation,args.extraction)
    except BaseException as exc:
        phase(root,"failed",error=str(exc)[:768])
        raise
