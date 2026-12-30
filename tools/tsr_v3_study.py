from pathlib import Path
import sys,subprocess
for name in ("tsr_v3_train.py","tsr_v3_eval.py"):
    subprocess.run([sys.executable,"-Bu",name],check=True)
print("complete")
