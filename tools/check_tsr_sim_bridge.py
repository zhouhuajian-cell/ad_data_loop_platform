"""Isolated synthetic geometry contract; no approval, task or simulation data are modified."""
import tempfile
from pathlib import Path
from unittest.mock import patch
import hashlib
import json
import numpy as np
import cv2
import tsr_sim_bridge as bridge
import tsr_sim_v2 as v2


def demo():
    with tempfile.TemporaryDirectory(dir=bridge._local(Path.cwd())) as tmp:
        root=Path(tmp)
        job=root/("a"*32)
        job.mkdir()
        folder=root/"RO"
        folder.mkdir()
        im=np.full((720,1280,3),(90,125,105),np.uint8)
        cv2.circle(im,(900,260),75,(16,16,230),-1)
        cv2.circle(im,(900,260),60,(240,240,240),-1)
        conflict=im.copy()
        cv2.putText(conflict,"50",(853,282),cv2.FONT_HERSHEY_SIMPLEX,2.3,(20,20,20),6)
        assert bridge._geometry(conflict,[824,184,976,336]) != "square"
        cv2.putText(im,"50",(855,282),cv2.FONT_HERSHEY_SIMPLEX,2.3,(20,20,20),6)
        source=folder/"test.png"
        assert cv2.imwrite(str(source),im)
        raw=source.read_bytes()
        key=hashlib.sha256(raw).hexdigest()
        box=[824,184,976,336]
        hit=dict(box=box,review_box=box,score=.95,cut=.89,label="max_speed",fine_conf=.97,
                 source=bridge.loop.VERSION,country="RO",fine_model="rc16sem-lite-v2",
                 tsr_track=dict(id=1,best=True,count=1),
                 qc3_check=dict(matched=True,unavailable=False,confidence=.93,iou=.91))
        route=dict(policy=bridge.loop.VERSION+"+qc3-075-b2",sha256=bridge.loop.WEIGHT,
                   fusion_sha256=bridge.loop.POLICY,qc3_sha256=bridge.QC_SHA,qc3_cut=.75,qc3_iou=.5)
        cfg=dict(mode="object",confidence=.35,tsr_route=route)
        payload=dict(config=cfg,approved=[key],rows=[dict(path=str(source),width=1280,height=720,sha256=key,hits=[hit])],
                     status=dict(config=cfg,id=job.name,state="review",tsr_tracks={"tracks":1}))
        for k,val in payload.items():
            (job/(k+".json")).write_text(json.dumps(val))
        def mock_overlay(folder,state,rows):
            state["fine35"]=dict(completed=True,errors=0,boxes=1,classified=1,version=hit["fine_model"],
                                 classes={"max_speed":"speed","Other":"other"})
        with patch.object(bridge,"_attach",side_effect=mock_overlay):
            result=bridge.export(job,"RO",root/"out",best_per_track=True)
        print("fixture",result)
        slots=bridge._read(root/"out/pool.json")["items"]
        assert len(slots)==1
        slot=slots[0]
        with patch.object(bridge.loop,"BASE",root/"out"):
            rec=bridge.loop.restore(slot["stem"],str(source),"RO",raw,im)
        assert rec["usable"]==1
        template=np.zeros((160,160,4),np.uint8)
        cv2.circle(template,(80,80),79,(20,20,218,255),-1)
        cv2.circle(template,(80,80),64,(244,244,244,255),-1)
        cv2.putText(template,"60",(34,103),cv2.FONT_HERSHEY_SIMPLEX,2.3,(16,16,16,255),6)
        rendered,reason=v2.clean_2d_render(im,slot["box"],v2.FAMILY[slot["shape"]],template)
        print("v2",slot["shape"],reason)
        assert rendered is not None
        assert rendered[0].shape==im.shape and np.any(rendered[0]!=im)
        print("PASS restore and Clean2D",rendered[3:5])


if __name__=="__main__":
    demo()
