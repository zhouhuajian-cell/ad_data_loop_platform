from pathlib import Path
import json,sys
from tsr_gain_render import locked
import tsr_v3_semantic_qc as sem
base=Path.cwd()
v2=base.parent/"tsr-gain-20261230"
with open("v2.jsonl","x") as dst:
    for prefix,folder in [("A",v2),("B",v2/"extra")]:
        for line in (folder/"result.jsonl").open():
            row=json.loads(line);row["idx"]=prefix+str(row["idx"])
            print(json.dumps(row),file=dst)
with locked():
    for src,output in [("v2.jsonl","v2sem.jsonl"),("result.jsonl","sem.jsonl"),("rim/result.jsonl","rim/sem.jsonl")]:
        print(src,sem.run(base/src,base/output,"cuda",24),flush=True)
