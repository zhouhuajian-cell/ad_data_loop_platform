"""Exercise both frozen business clients with the same image, in both orders."""
import json
import os
from pathlib import Path
import sys
import numpy as np
from PIL import Image
import torch
from transformers import SiglipProcessor


def main():
    cfg=json.loads(Path(sys.argv[1]).read_bytes())
    spec=cfg['profiles']['production']
    os.environ.update(PERCEPTION_BUILD=spec["build"],PERCEPTION_SOCKET=spec["socket"],PERCEPTION_REQUIRE_SERVICE="1")
    sys.path.insert(0,"/opt/ue5_synth/tools")
    import frame_screen
    sys.path.insert(0,spec["tools"])
    import perception_rpc as rpc
    from perception_objects import ObjectEncoder
    torch.set_num_threads(1)
    def stats():
        hub=rpc.call("health")[0]["hub"]
        return hub["frame_results"]["metrics"]
    def delta(op,before):
        after=stats()
        return [after.get(op+"_"+k,0)-before.get(op+"_"+k,0) for k in ("hits","misses")]
    # The actual frozen FrameScreen feature method, without loading an unrelated detection head.
    screen=frame_screen.Matcher.__new__(frame_screen.Matcher)
    screen.device="cpu"
    screen.dtype=torch.float16
    screen.proc=SiglipProcessor.from_pretrained(frame_screen.MODEL,local_files_only=True)
    screen.model=rpc.RemoteEncoder()
    clip=ObjectEncoder({})
    images=[Image.open(p).convert("RGB") for p in sorted(Path("/opt/datasets/tsr7_v4/images/val").glob("*.jpg"))[:4]]
    assert len(images)==4
    a,b,c,d=images
    screen_first=screen.features([a,b,d])
    before=stats()
    clip_read=clip.features([b,c,a])
    print("frame to clip",delta("image",before),flush=True)
    assert delta("image",before)==[2,1] and torch.equal(clip_read[[2,0]],screen_first[:2])
    before=stats()
    second=clip.features([c,d])
    assert delta("image",before)==[0,2]  # Unequal batch size is a new contract.
    before=stats()
    other=screen.features([c,b])
    print("clip to frame",delta("image",before),flush=True)
    assert delta("image",before)==[1,1] and torch.equal(second[0],other[0])
    # Compare assembled output against a genuine forced recomputation.
    original=rpc.send
    def force(s,info,arrays=()):
        return original(s,dict(info,refresh=True),arrays)
    rpc.send=force
    reference=clip.features([b,c,a])
    rpc.send=original
    print("full batch equality",torch.equal(reference,clip_read),float((reference-clip_read).abs().max()),flush=True)
    assert torch.equal(reference,clip_read)
    frames=[np.asarray(im.resize((640,384)))[:,:,::-1].copy() for im in images]
    def detect(ids,confidence=.25):
        return rpc.call("detect",[frames[i] for i in ids],weight=rpc.core.OBJECT_MODEL,prompts=[],
                        options=dict(imgsz=960,conf=confidence))[1]
    detect([0,1,2])
    before=stats()
    mixed=detect([2,3,0])
    assert delta("detect",before)==[2,1]
    rpc.send=force
    expected=detect([2,3,0])
    rpc.send=original
    assert all(np.array_equal(x,y) for x,y in zip(mixed,expected))
    before=stats()
    detect([2,3,0],.31)
    assert delta("detect",before)==[0,3]
    print("partial YOLO parity and threshold isolation",stats())
    print("bidirectional confirmed")


if __name__=="__main__":
    main()
