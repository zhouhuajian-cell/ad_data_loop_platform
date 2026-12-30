"""Serialize GPU leases and launch the final paired training in an isolated directory."""
from pathlib import Path
import time,subprocess,sys
def run(*args,cwd="."):
    subprocess.run([sys.executable,"-Bu",*args],cwd=cwd,check=True)
for _ in range(150):
    if Path("mixed/auxiliary.npz").exists():break
    time.sleep(2)
else:raise RuntimeError("baseline incomplete")
time.sleep(3)
run("tsr33_run.py","qc","split")
run("tsr35_gap.py")
run("tsr35_study.py",cwd="final")
