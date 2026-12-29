"""Regression checks for the P0 cross-module contracts."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import tsr_p0_bundle as bundle
import tsr_p0_package as pack
import tsr_p0_scan as scan
import tsr_p0_run as runner
from tsr_p0_queue import Queue


class Integration(unittest.TestCase):
    def test_geometry_counts_are_exclusive(self):
        def reason(*boxes):
            row={"hits":[{"box":b} for b in boxes]}
            return scan.shapes(row,None,lambda _,b:"square" if b[-1]==25 else "unknown",24)
        self.assertEqual(reason([0,0,23,24]),"small")
        self.assertEqual(reason([0,0,23,24],[0,0,50,24]),"aspect")
        self.assertEqual(reason([0,0,50,24],[0,0,24,24]),"shape")
        self.assertEqual(reason([0,0,24,24],[0,0,24,25]),"candidate")

    def test_failed_queue_not_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            info=dict(job_id="demo",source_job="source",country="RO",scanned=2,excluded=0,valid=2,
                      candidates=2,detected=2,boxes=2,batch_size=1)
            q=Queue(root/"queue.db")
            try:
                q.enqueue("demo",[dict(frame_id="a"),dict(frame_id="b")],1)
                t=q.claim("demo","first")
                self.assertTrue(q.fail("demo",t["token"],"IO",1))
                r=runner.progress(root,q,info,"running")
                self.assertEqual(r["counts"]["failed"],1)
                self.assertFalse(r["delivery"]["readback"])
                self.assertEqual(r["counts"]["delivered"],0)
                with self.assertRaises(ValueError):
                    runner.progress(root,q,dict(info,candidates=3),"running")
            finally:
                q.close()

    def test_cross_country_and_fractional_xml(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            def sample(level,cc):
                def put(n):
                    raw=cv2.imencode(".jpg",np.full((80,100,3),n,np.uint8))[1].tobytes()
                    p=root/str(n)
                    p.write_bytes(raw)
                    return str(p),hashlib.sha256(raw).hexdigest()
                path,fid=put(level)
                dest,sha=put(level+1)
                a,b=[1,1,31,31],[45,11,74,40]
                tid="9"*64
                f=dict(camera="front",source_job="task",model="xml",cut=.85,
                       path=path,frame_id=fid,sha256=fid,country=cc,width=100,height=80,timestamp_ms=1,
                       targets=[dict(box=a,score=1,shape="circle",target_id=tid,usable=True)])
                label=dict(shape="circle",semantic_verified=True,**{"class":"speed_limit_70"})
                obj=dict(label,target_id=tid,bbox=a,source_bbox=a,material="verified.png")
                old=dict(ID="1",fValue="30",edgePts00X="45.4",edgePts00Y="11",edgePts01X="73.9",edgePts01Y="39.3")
                truth=dict(sha256=fid,trusted=True,complete=True,source="test",
                           objects=[dict(label,bbox=a),dict(label,bbox=b,xml_attributes=old,
                                                            **{"class":"speed_limit_30"})])
                return dict(frame=f,objects=[obj],image=dest,image_sha256=sha,
                            quality=dict(status="passed",rc10m=True,passed=True)),{fid:truth}
            de,truth=sample(100,"DE")
            ro,_=sample(200,"RO")
            p=pack.build_package([de],root,"formal",truth)
            m=pack.readback(p)
            self.assertEqual((m["country"],m["object_count"]),("DE",2))
            self.assertIn(b'edgePts00X="45.4"',next(p.glob("*.xml")).read_bytes())
            with self.assertRaises(ValueError):
                pack.build_package([de,ro],root)
            obj=next(iter(truth.values()))["objects"][1]
            obj["xml_attributes"]["fValue"]="80"
            with self.assertRaises(ValueError):
                pack.build_package([de],root,"formal",truth)

    def test_non_numeric_score_not_allowed(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"test.csv"
            bundle.table(f,[["=formula","@command"]])
            self.assertIn("'=formula,'@command",f.read_text(encoding="utf-8-sig"))
