"""One isolated RC10M model per queued 8010 scan, using the frozen loop inference code."""
import hashlib
import json
import os
import sys
from contextlib import redirect_stdout
from pathlib import Path

from rc10m_infer import ROOT, ARM, HOME, POLICY, WEIGHT


def run():
    sys.path[:0] = [str(ROOT / p) for p in (
        "rc10_1228/src", "tsr-recovery-rc8-20261227/pkg01", "tsr-single-rc9-20261227/src",
        "v4-rc5-20261227", "v4-rc3-20261226/rc4", "v4-rc3-20261226",
        "tsr-first-stage-20261227", "v3-ro-20261226")]
    from tsr_rc8_forward import infer
    from tsr_rc8_eval import attach, select
    from tsr_rc8_features import encoder
    from tsr_rc8_face import checked_heads
    from tsr_rc10_detector import Arm
    from tsr_country import digest
    from ultralytics import YOLO
    import torch
    import cv2
    import numpy as np

    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    weights, policy = ARM / "fit/fit/weights/best.pt", ARM / "policy/policy.json"
    if digest(weights) != WEIGHT or digest(policy) != POLICY:
        raise ValueError("RC10M weight/policy mismatch")
    state = json.loads(policy.read_bytes())
    params = dict(state["choice"]["params"], cut=.001)
    if not torch.cuda.is_available():
        raise RuntimeError("GPU unavailable")
    # The queue and frame worker already hold both leases. Never acquire them twice.
    import fcntl
    for fd, expected in zip(sys.argv[1:], ("/data/avsynth/state/clip_flow/.mining.lock",
                                          "/data/render_hybrid/.objtask.lock")):
        if not os.path.samefile("/proc/self/fd/" + fd, expected):
            raise RuntimeError("wrong queue lease")
        fcntl.flock(int(fd), fcntl.LOCK_EX | fcntl.LOCK_NB)
    if len(sys.argv) != 3:
        raise RuntimeError("missing queue leases")
    free, total = torch.cuda.mem_get_info()
    if free < total * .60 + 1536 * 1024**2:
        raise RuntimeError("insufficient GPU headroom")
    torch.cuda.set_per_process_memory_fraction(min(.64, (free - 1536 * 1024**2) / total))
    with torch.inference_mode():
        heads = checked_heads(HOME / "heads1", state["face"])
        net = YOLO(str(weights))
        Arm("rc10m").check(net.model)
        enc = encoder("cuda")
        print("READY", file=sys.__stdout__, flush=True)
        for line in sys.stdin:
            sha = json.loads(line)
            raw = Path("frame.png").read_bytes()
            if hashlib.sha256(raw).hexdigest() != sha:
                raise ValueError("frame integrity error")
            image = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
            pred = infer(net, image, 1536, 0, "tiles")
            pred.update(single_front=True, sha=sha)
            hits = attach([(image, pred)], enc, heads)[0]["hits"]
            dets = [dict(box=list(map(int, h["box"])), score=float(h["score"]),
                         tsr_class=str(h["tsr_class"])) for h in select(hits, params, WEIGHT)]
            print(json.dumps(dets, allow_nan=False), file=sys.__stdout__, flush=True)


if __name__ == "__main__":
    with redirect_stdout(sys.stderr):
        run()
