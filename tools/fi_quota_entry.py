import sys
from pathlib import Path
if not Path(__file__).with_name("tsr_quota_entry.py").exists(): sys.path.insert(0, "/opt/ue5_synth/tools")
from tsr_quota_entry import *

if __name__=="__main__":
    if len(sys.argv)==1: sys.argv.append(str(BASE / "config/fi_strict_20x50.json"))
    raise SystemExit(main())
