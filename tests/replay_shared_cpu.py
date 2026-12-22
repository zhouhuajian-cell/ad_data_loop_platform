"""Read-only regional CPU smoke test of shared service and production consumers."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

if __name__ == "__main__":
    if os.getenv("CUDA_VISIBLE_DEVICES") != "-1" or not os.getenv("PERCEPTION_SOCKET","").startswith("/dev/shm/perception-rc."):
        raise RuntimeError("requires private CPU replay socket")
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
    import cv2
    import perception_rpc as rpc
    import perception_pipeline as core
    from production_perception import protected_regions, sign_candidates
    from clip_evidence import Detector
    from replace_sign import detect_signs
    from auto_qc import gate4_model_check
    from gnd_clip_world import Segmenter

    cv2.setNumThreads(1)
    health = rpc.call("health")[0]
    assert health["manifest"]==core.manifest()
    print("build",core.release_id(),flush=True)
    db=sqlite3.connect("file:/opt/ad_mining/workspace/mining.db?mode=ro",uri=True)
    detector=Detector(batch=2)
    rows=[json.loads(s) for name in ("context_holdout.jsonl","context_daylight.jsonl")
          for s in Path(__file__).with_name(name).read_text().splitlines()]
    from clip_static_obstacle_worker import load_static_model
    from ultralytics import YOLO
    import numpy as np
    world,_=load_static_model(["person","traffic cone","bicycle"])
    local=YOLO(core.SIGN_MODEL)
    try:
        for region,name in enumerate(("Oversea_东南亚","Oversea_南美")):
            paths=[]
            selected=[r for r in rows if r[0]==region][:int(os.getenv("REPLAY_LIMIT","4"))]
            for _,idx,digest,_ in selected:
                src=db.execute("""SELECT image_path FROM assets WHERE project_id=(
                    SELECT id FROM projects WHERE name=?) AND vector_id=?""",(name,idx)).fetchone()[0]
                assert hashlib.sha256(Path(src).read_bytes()).hexdigest()==digest
                paths.append(src)
            first=cv2.imread(paths[0])
            direct=local.predict(first,device="cpu",imgsz=960,conf=.25,verbose=False)[0]
            remote=detector.tsr.predict(first,imgsz=960,conf=.25)[0]
            core.check_release(remote.perception_release)
            np.testing.assert_allclose(direct.boxes.data.numpy(),remote.boxes.data.numpy(),rtol=1e-5,atol=1e-4)
            cleaned=world.predict(first,imgsz=960,conf=.35,verbose=False)[0]
            print("TSR parity",len(remote.boxes),"world",len(cleaned.boxes),flush=True)
            result=detector.run(paths)
            assert len(result["frames"])==len(paths)>0
            totals=dict(frames=0,objects=0,signs=0,protected=0,candidates=0,qc=0)
            for frame in result["frames"]:
                assert frame["readable"]
                image=cv2.imread(frame["path"])
                totals["frames"]+=1
                totals["objects"]+=len(frame["objects"])
                totals["signs"]+=len(frame["signs"])
                for sign in frame["signs"][:1]:
                    box=[v*image.shape[1-j%2] for j,v in enumerate(sign["box"])]
                    ok,detail=gate4_model_check(image,box,sign["label"])
                    assert detail["model_check"] not in ("unavailable","infer_failed","skipped")
                    totals["qc"]+=int(detail["model_check"]!="too_small")
                totals["protected"]+=int(protected_regions(frame,image.shape).any())
                dets=detect_signs(image)
                candidates=sign_candidates(dets,frame,image.shape[1],image.shape[0])
                totals["candidates"]+=len(candidates)
                for d in candidates[:1]:
                    ok,detail=gate4_model_check(image,d["bbox"],d["class"])
                    assert detail["model_check"] not in ("unavailable","infer_failed","skipped")
                    totals["qc"]+=int(detail["model_check"]!="too_small")
            # Require parity on a non-empty detection as well as the first frame.
            positive=next((f for f in result["frames"] if f["signs"]),None)
            if positive:
                image=cv2.imread(positive["path"])
                direct=local.predict(image,device="cpu",imgsz=960,conf=.25,verbose=False)[0]
                remote=detector.tsr.predict(image,imgsz=960,conf=.25)[0]
                assert len(remote.boxes)>0
                np.testing.assert_allclose(direct.boxes.data.numpy(),remote.boxes.data.numpy(),rtol=1e-5,atol=1e-4)
                print("non-empty parity",len(remote.boxes),flush=True)
            print(name,totals,flush=True)
            print("counts",rpc.call("health")[0]["counts"],flush=True)
            seg=Segmenter()
            for j in sorted({min(3,len(paths)-1),len(paths)-1}):
                road,erase,ego=seg.masks(cv2.resize(cv2.imread(paths[j]),(640,360)))
                assert road.shape==erase.shape==ego.shape==(360,640)
                print("GND",selected[j][1],"road pixels",int(road.sum()),flush=True)
                if selected[j][1]==1058912:
                    assert not road.any(), "indoor image unexpectedly contains road"
                if j==3:
                    assert road.any(), "missing road on reviewed driving frame"
    finally:
        detector.close()
        db.close()
    from PIL import Image
    from transformers import AutoProcessor
    from perception_visual import ground
    pil=Image.fromarray(first[:,:,::-1])
    for name in core.ENCODERS:
        processor=AutoProcessor.from_pretrained(name,local_files_only=True)
        encoder=rpc.RemoteEncoder(name)
        feature=encoder.get_image_features(**processor(images=pil,return_tensors="pt"))
        text=encoder.get_text_features(**processor(text=["a pedestrian"],return_tensors="pt",padding="max_length"))
        assert feature.shape==text.shape and feature.isfinite().all() and text.isfinite().all()
        print(name,tuple(feature.shape),flush=True)
    print("DINOv2 features",rpc.describe([pil]).shape,flush=True)
    print("grounded",len(ground(pil,{"pedestrian":"pedestrian"})),flush=True)
    import tempfile
    import production_perception as prod
    with tempfile.TemporaryDirectory(dir=Path(os.environ["PERCEPTION_SOCKET"]).parent) as tmp:
        task=Path(tmp)
        files=[dict(path=paths[0],sha256=selected[0][2])]
        prod.write_json(task/"source_files.json",dict(files=files))
        digest=hashlib.sha256((task/"source_files.json").read_bytes()).hexdigest()
        prod.write_json(task/"provenance.json",dict(source_files_sha256=digest))
        prod.prepare_task(task)
        snapshot=prod.verify_task_evidence(task)
        assert snapshot["frame_count"]==1
        core.check_release(snapshot["release"])
        lookup=prod.frame_evidence_lookup(task)
        assert os.path.realpath(paths[0]) in lookup
        print("isolated source -> Clip -> render evidence -> verification",snapshot["frame_count"],flush=True)
    print(rpc.call("health")[0]["counts"])
