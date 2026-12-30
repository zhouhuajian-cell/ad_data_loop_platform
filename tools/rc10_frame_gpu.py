"""One isolated RC10M model per queued 8010 scan, using the frozen loop inference code."""
import hashlib
import json
import os
import math
import sys
from contextlib import redirect_stdout
from pathlib import Path

from rc10m_infer import ROOT, ARM, HOME, POLICY, WEIGHT


def multiview(net, images, views, floor):
    # Ultralytics pads unlike shapes to a square. Group exact shapes so the
    # preprocessing and six-tile geometry stay identical to the single-frame path.
    from collections import defaultdict
    groups = defaultdict(list)
    predictions = []
    for image in images:
        h,w = image.shape[:2]
        pred = dict(size=[w,h],tiles=[])
        predictions.append(pred)
        for key,side in (("primary",1536),("control",1152)):
            groups[side,h,w].append((pred,key,image))
        for rect in views(w,h):
            x,y,r,b = rect
            item = dict(rect=rect)
            pred["tiles"].append(item)
            groups[960,b-y,r-x].append((item,"boxes",image[y:b,x:r]))
    for (side,_,_), group in groups.items():
        for start in range(0,len(group),4):
            chunk = group[start:start+4]
            outputs = net.predict([im.copy() for _,_,im in chunk],device=0,batch=len(chunk),
                                  imgsz=side,iou=.7,conf=floor,verbose=False,save=False)
            if len(outputs)!=len(chunk):
                raise RuntimeError("incomplete RC10M batch")
            for (target,key,_),result in zip(chunk,outputs):
                if not result.boxes.data.is_cuda:
                    raise RuntimeError("GPU expected")
                target[key] = result.boxes.data.cpu().tolist()
    return predictions


class CudaQC:
    def __init__(self, model):
        self.model = model

    def predict(self, image, **options):
        options["device"] = 0
        return self.model.predict(image, **options)


def review(image, detections, model, qc, cv2):
    full = None
    for det in detections:
        box = det["box"]
        check = qc._match(box, qc._predict(model,image,box), "crop")
        if not check["matched"]:
            if full is None:
                full = qc._predict(model,image)
            check = qc._match(box,full,"full")
        x,y,r,b = box
        gray = cv2.cvtColor(image[y:b,x:r],cv2.COLOR_BGR2GRAY)
        det.update(qc3_check=check, sharpness=round(float(cv2.Laplacian(gray,cv2.CV_32F).var()),3))


def run():
    sys.path[:0] = [str(ROOT / p) for p in (
        "rc10_1228/src", "tsr-recovery-rc8-20261227/pkg01", "tsr-single-rc9-20261227/src",
        "v4-rc5-20261227", "v4-rc3-20261226/rc4", "v4-rc3-20261226",
        "tsr-first-stage-20261227", "v3-ro-20261226")]
    from tsr_rc8_forward import views, FLOOR, infer
    import tsr_qc3_cpu as qc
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
        if digest(qc.WEIGHT)!=qc.SHA:
            raise ValueError("wrong QC3 weights")
        secondary = YOLO(str(qc.WEIGHT))
        if secondary.task!="detect" or secondary.names!=dict(enumerate(qc.NAMES)):
            raise ValueError("unexpected QC3 taxonomy")
        reviewer = CudaQC(secondary)
        print("READY",file=sys.__stdout__,flush=True)
        stream = sys.stdin.buffer
        for line in stream:
            requests = json.loads(line)
            if not 1 <= len(requests) <= 6:
                raise ValueError("unexpected batch size")
            images = []
            for w,h,cut,sha in requests:
                if not (0 < w*h <= 40000000 and .01 <= cut <= 1):
                    raise ValueError("bad request")
                raw = stream.read(w*h*3)
                if len(raw)!=w*h*3 or hashlib.sha256(raw).hexdigest()!=sha:
                    raise ValueError("pixel integrity")
                images.append(np.frombuffer(raw,np.uint8).reshape(h,w,3))
            try:
                predictions = multiview(net,images,views,FLOOR)
            except torch.cuda.OutOfMemoryError:
                predictions = None
            if predictions is None:
                torch.cuda.empty_cache()
                predictions = [infer(net,im,1536,0,"tiles") for im in images]
            for pred,req in zip(predictions,requests):
                pred.update(single_front=True,sha=req[3])
            # Keep face classification independent of other frames in a batch.
            evidence = [attach([(im,pred)],enc,heads)[0] for im,pred in zip(images,predictions)]
            result = []
            for image,ev,(w,h,cut,_) in zip(images,evidence,requests):
                dets = []
                selected = select(ev["hits"],params,WEIGHT)
                if any(abs(float(h["score"])-cut)<.003 for h in selected):
                    # Single-frame tie break at the operating threshold.
                    single = infer(net,image,1536,0,"tiles")
                    single.update(single_front=True,sha=ev["sha"])
                    exact = attach([(image,single)],enc,heads)[0]
                    selected = select(exact["hits"],params,WEIGHT)
                for hit in selected:
                    x,y,r,b = map(int,hit["box"])
                    score = float(hit["score"])
                    if not math.isfinite(score):
                        raise ValueError("non-finite RC10M score")
                    if cut<=score<=1 and 0<=x<r<=w and 0<=y<b<=h:
                        dets.append(dict(box=[x,y,r,b],score=score,tsr_class=str(hit["tsr_class"])))
                review(image,dets,reviewer,qc,cv2)
                result.append(dets)
            print(json.dumps(dict(rows=result,peak_mib=round(torch.cuda.max_memory_allocated()/2**20)),
                             allow_nan=False),file=sys.__stdout__,flush=True)


if __name__=="__main__":
    with redirect_stdout(sys.stderr):
        run()
