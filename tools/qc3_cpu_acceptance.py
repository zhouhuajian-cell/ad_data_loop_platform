"""Recreate historical JPEGs in a temporary directory. Never submit jobs."""
import hashlib
import inspect
import json
from pathlib import Path
import subprocess
import sys


def remote(jobs, live):
    import cv2
    import numpy as np
    import tempfile
    import time
    from collections import Counter
    from unittest.mock import patch
    base = "/opt/ue5_synth/tools"
    stage = "/opt/ue5_releases/qc3-dual-20261229-01/stage/tools"
    sys.path[:0] = [base] if live else [stage,base]
    from render_selected import square_counts, supplement_squares
    from tsr_qc3_cpu import Client
    import tsr_engine
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    counts = square_counts()
    diffs = Counter()
    latency = []
    client = Client()
    try:
        with tempfile.TemporaryDirectory(prefix="qc3-test-") as d:
            path = Path(d)/"frame.jpg"
            for src, ref, gpu in jobs:
                data = Path(src["path"]).read_bytes()
                assert hashlib.sha256(data).hexdigest()==src["sha"]==ref["sha"]
                image = cv2.imdecode(np.frombuffer(data,np.uint8),1)
                asset = material_path(Path("/data/tsr_library_v2/RO").resolve(),ref["asset"])
                cv2.setRNGSeed(1229)
                np.random.seed(1229)
                # Frozen independent evidence is valid only for an identical JPEG.
                with patch.object(tsr_engine,"check_frame",return_value=("unchecked",[ref])):
                    result = trial(image,src["box"],neighbors(src,src["box"]),"square",cv2.imread(str(asset),-1),True)
                assert result["bbox"] == ref["bbox"]
                assert hashlib.sha256(result["final"]).hexdigest()==ref["jpeg_sha"]==gpu["jpeg_sha"]
                path.write_bytes(result["final"])
                obj = dict(scene_shape="square",bbox=ref["bbox"],rc10m_check={"matched":ref["rc10m"]},
                           square_qc=ref["square_qc"])
                rec = dict(object_index=0,status=ref["status"],reason=ref["reason"],pixel_check={"passed":ref["pixel"]})
                start = time.monotonic()
                supplement_squares([obj],[rec],counts,client,str(path),ref["jpeg_sha"])
                latency.append(time.monotonic()-start)
                check = obj["qc3_check"]
                assert not check["unavailable"] and check["review_only"]
                expected = gpu["status"]=="passed" and gpu["square_qc"]["confidence"]>=.75
                if check["matched"] != expected:
                    diffs["cpu_only" if check["matched"] else "gpu_only"] += 1
                if check["route"]=="candidate":
                    assert ref["rc10m"] and check["matched"] and not obj["square_qc"]["defects"]
    finally:
        client.close()
    assert counts["qc3_checked"]==sum(counts["qc3_"+x] for x in ("candidate","hold","exception"))==len(jobs)
    print(json.dumps(dict(counts=counts,differences=diffs,seconds=sum(latency),first=latency[0],
                          median=float(np.median(latency)),p95=float(np.percentile(latency,95)))))


if __name__ == "__main__" and "__file__" in globals():
    import ro_jpeg_model as r
    folder = Path(sys.argv[1])
    def load(name):
        return json.loads((folder/(name+".json")).read_bytes())
    sources = {s["index"]:s for s in load("replay570")}
    jobs = []
    for ref, gpu in zip(load("qc3-base"),load("qc3-replay"),strict=True):
        if ref["status"]!="unchecked":
            continue
        src = sources[ref["index"]]
        assert ref["reason"]=="no_matching_detection" and ref["pixel"] and src["box"]==ref["box"]
        jobs.append([src,ref,gpu])
    assert len(jobs)==179
    jobs.sort(key=lambda j:not (j[2]["status"]=="passed" and j[2]["square_qc"]["confidence"]>=.75))
    live = "--live" in sys.argv
    if live:
        jobs = jobs[:3]+jobs[-2:]
    code = ("import hashlib,json,sys\nfrom pathlib import Path\n" +
            "\n".join(inspect.getsource(f) for f in (r.material_path,r.neighbors,r.trial,remote)) +
            f"\nremote(json.load(sys.stdin),{live})\n").encode()
    cmd = ("cd /opt/ue5_releases/qc3-dual-20261229-01/check && CUDA_VISIBLE_DEVICES=-1 OMP_NUM_THREADS=1 "
           "OPENBLAS_NUM_THREADS=1 /opt/ad_mining/venv/bin/python -B -c "
           f"'import sys;exec(sys.stdin.buffer.read({len(code)}))'")
    subprocess.run(["ssh","root@10.2.248.34",cmd],input=code+json.dumps(jobs).encode(),check=True)
