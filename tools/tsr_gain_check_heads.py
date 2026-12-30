"""Run each arm in its own inference process and release GPU memory in between."""
import subprocess,sys,time
from pathlib import Path
for _ in range(90):
    if "trained sim" in Path("det.log").read_text():break
    time.sleep(1)
else:raise RuntimeError("training incomplete")
for arm in ("real","sim"):
    subprocess.run([sys.executable,"-Bu","tsr_gain_detector.py",arm,*sys.argv[1:]],check=True)
if sys.argv[1:]==["auxiliary"]:
    subprocess.run([sys.executable,"-Bu","tsr_gain_joint.py","auxiliary"],check=True)
print("complete")
