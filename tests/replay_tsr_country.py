"""Offline signed snapshot replay, CPU-only detectors; borrow the Hub's shared SigLIP operator."""
import argparse
import fcntl
import json
from pathlib import Path
import sys
from collections import Counter
from contextlib import ExitStack
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_country import COUNTRIES,Release,digest,FineHeads,country
from tsr_mining import iou
from tsr_acceptance import evaluate


def replay(root,manifest,panel,output):
    import cv2
    import torch
    from PIL import Image
    import ultralytics.utils.torch_utils as tu
    import perception_engine as engine
    import scene_adapter
    from train_per_country_heads import map_xml_object_to_class
    from tsr_production import simulate,update_xml,verify_render
    from tsr_geometry import bounds
    if torch.cuda.is_available() or engine.core.service_endpoint():
        raise RuntimeError("Start replay with CUDA_VISIBLE_DEVICES=-1 and without a worker socket")
    cv2.setNumThreads(1)
    tu.NUM_THREADS=4
    torch.set_num_threads(4)
    release=Release(manifest,manifest.parent.name,evaluation=True)
    config=json.loads(panel.read_bytes())
    registry=Path(config["registry"])
    if digest(registry)!=config["pin"]:
        raise ValueError("Hub pin changed")
    spec=json.loads(registry.read_bytes())["profiles"]["production"]
    output.mkdir(parents=True,exist_ok=False)
    results={}
    with scene_adapter._client_process(spec,"production",config["pin"]) as hub:
        def vectors(images):
            with ExitStack() as stack:
                for path in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
                    lease=stack.enter_context(open(path,"a"))
                    fcntl.flock(lease,fcntl.LOCK_EX)
                return hub.vectors(images)
        miner=engine.traffic_sign_miner(dict(expand=False,confidence=.35))
        miner.release=release
        miner.fine=FineHeads(release,vectors)
        for cc in release.data['routes']:
            d=root/cc
            out=output/cc
            out.mkdir()
            rows=json.loads((d/"set.json").read_bytes())
            fine={}
            qc=Counter()
            for row in rows:
                key=row["sha"]
                path=d/(key+".jpg")
                if digest(path)!=key or digest(d/(key+".xml"))!=row["xml"]:
                    raise ValueError("source changed")
                image=cv2.imread(str(path))
                source=row["path"]
                if country(source,cc)!=cc:
                    raise ValueError("conflicting country")
                def detect(bgr):
                    return miner.match([Image.fromarray(bgr[:,:,::-1])],cc)[0]
                hits=detect(image)
                fine[key]=hits
                doc=ET.parse(d/(key+".xml")).getroot()
                objects=doc.findall(".//TrafficSign/Object")
                boxes=[bounds(obj.attrib) for obj in objects]
                for idx,hit in enumerate(hits):
                    j=max(range(len(boxes)),key=lambda i:iou(boxes[i],hit["box"]),default=None)
                    if j is None or iou(boxes[j],hit["box"])<.75:
                        continue
                    obj=objects[j]
                    shape=obj.get("shape","").lower()
                    if shape not in ("circle","triangle"):
                        continue
                    target="Warning_Child" if shape=="triangle" else ("Ban_TurnLeft" if cc=="CN" else "Ban_NoEntry")
                    if map_xml_object_to_class(obj.attrib)==target:
                        continue
                    try:
                        rendered,record=simulate(release,image,hits,idx,target,shape,[b for k,b in enumerate(boxes) if j!=k])
                    except ValueError as exc:
                        qc[str(exc)]+=1
                        continue
                    qc["rendered"]+=1
                    try:
                        jpg,record=verify_render(rendered,record,detect)
                    except ValueError as exc:
                        qc[str(exc)]+=1
                        break
                    xml=update_xml(doc,j,record)
                    if map_xml_object_to_class(ET.fromstring(xml).findall(".//TrafficSign/Object")[j].attrib)!=target:
                        raise ValueError("round trip XML mismatch")
                    (out/(key+".jpg")).write_bytes(jpg)
                    (out/(key+".xml")).write_bytes(xml)
                    (out/(key+".json")).write_text(json.dumps(record))
                    qc["verified"]+=1
                    break
            (d/(release.pin+".json")).write_text(json.dumps(fine))
            results[cc]=dict(qc)
            print(cc,dict(qc),flush=True)
    report=evaluate(root,manifest,release.pin+".json")
    report.update(simulation=results,hub=config["pin"])
    (output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for name in ("root","manifest","panel","output"):
        cli.add_argument(name,type=Path)
    replay(**vars(cli.parse_args()))
