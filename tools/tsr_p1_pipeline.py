"""Reproducible isolated RO P1 pass. No publishing into the production service."""
import argparse
import json
import os
import shutil
import sys
import subprocess
from pathlib import Path

from tsr_p0_pipeline import exclusive
from tsr_p0_scan import atomic,read,digest
from tsr_p1_sources import BASE
from tsr_p1_batch import ID


def sources():
    from tsr_p1_truth_search import search, RUNS, ARCHIVE, STATE
    from tsr_p1_sources import load_sources
    blocked=set(read("suppress-samples.json"))
    if len(blocked)!=600:
        raise ValueError("unexpected suppressed cohort")
    binding={}
    for frame,_ in load_sources(Path("scan")):
        fid=frame["frame_id"]
        if fid in blocked:
            continue
        binding[fid]=dict({k:frame[k] for k in ("frame_id","width","height","timestamp_ms","source_job","camera")},
                          path_sha256=digest(frame["path"].encode()),path=frame["path"])
    stat,hits=search(binding,blocked,RUNS,ARCHIVE,STATE)
    atomic(Path("audit/search.json"),stat)
    atomic(Path("source-bindings.json"),binding)
    # Matches are leads, not automatically trusted truth.
    if any(hits.values()):
        atomic(Path("audit/truth-leads.json"),{k:sorted(v) for k,v in hits.items()})


def run(directory):
    directory=directory.resolve()
    if (Path("/data/tsr_p0_runs") not in directory.parents or directory==BASE or BASE in directory.parents):
        raise ValueError("select a separate RO experiment root")
    os.umask(0o077)
    directory.mkdir(exist_ok=True,parents=True)
    code=Path(__file__).resolve().parent
    os.chdir(directory)
    for d in ("runtime","audit"):
        Path(d).mkdir(exist_ok=True)
    for key in "HOME XDG_CACHE_HOME YOLO_CONFIG_DIR MPLCONFIGDIR".split():
        os.environ[key]=str(directory/"runtime")
    for key in ("OMP","OPENBLAS","MKL","NUMEXPR"):
        os.environ[key+"_NUM_THREADS"]="1"
    os.environ.update(YOLO_OFFLINE="true",YOLO_AUTOINSTALL="false",HF_HUB_OFFLINE="1",
                      OPENCV_OPENCL_RUNTIME="disabled",CUDA_CACHE_DISABLE="1")
    def stage(name,*argv):
        subprocess.run([sys.executable,"-B",str(code/(name+".py")),*argv],check=True)
    with exclusive(directory):
        source=BASE/"suppress-samples.json"
        local=Path(source.name)
        if not local.exists():
            shutil.copyfile(source,local)
        if local.read_bytes()!=source.read_bytes():
            raise ValueError("suppression policy mismatch")
        if not Path("scan/complete.json").exists():
            stage("tsr_p0_scan","scan")
        if not Path("tracks.json").exists() or not Path("history.json").exists():
            stage("tsr_p1_sources")
        if not Path("screen.json").exists():
            stage("tsr_p1_screen")
        if not Path("source-bindings.json").exists():
            sources()
        if not (directory/ID/"release/receipt.json").exists():
            stage("tsr_p1_batch","--prepare")
            if not Path("relocated.json").exists():
                stage("tsr_p1_relocate")
            stage("tsr_p1_rescue")
            stage("tsr_p1_balance")
        if not (directory/ID/"release/audit.json").exists():
            stage("tsr_p1_release")
        if not (directory/ID/"symbols/symbol.json").exists():
            stage("tsr_p1_symbol")
        stage("tsr_p1_symbol_retry")
        if not (directory/ID/"final/audit.json").exists():
            stage("tsr_p1_select")
        stage("tsr_p1_catalog_guard")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("directory",type=Path)
    run(ap.parse_args().directory)
