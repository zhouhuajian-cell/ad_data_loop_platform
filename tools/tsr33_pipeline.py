"""Serial offline GPU work. Stop on unexpected manifests or a failed lease."""
import sys,time,subprocess
from pathlib import Path
for shape,total in (("triangle",237),("circle",251)):
    file=Path(shape)/"result.jsonl"
    for attempt in range(60):
        if len(file.read_bytes().splitlines())==total: break
        time.sleep(2)
    else:raise RuntimeError("incomplete "+shape)
    subprocess.run([sys.executable,"-Bu","tsr33_run.py","qc",shape],check=True)
for which in ("triangle","circle"):
    subprocess.run([sys.executable,"-Bu","tsr33_eval.py",which],check=True)
subprocess.run([sys.executable,"-Bu","tsr33_study.py"],check=True)
