"""Synthetic fixtures only. Never run a destructive test against platform state."""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import cv2

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from task_delete import _remove_legacy,_verify_screen_extras
from tsr35_surface import no_entry,_surface,pigment

class DeliveryTests(unittest.TestCase):
    def test_glyph(self):
        tile=np.zeros((100,100,4),np.uint8)
        cv2.circle(tile,(50,50),48,(20,30,200,255),-1)
        self.assertFalse(no_entry(tile))
        cv2.rectangle(tile,(10,41),(90,59),(245,246,250,255),-1)
        self.assertTrue(no_entry(tile))
        self.assertFalse(no_entry(np.rot90(tile).copy()))

    def test_round_zone(self):
        from tsr_shape_guard import is_single_sign
        tile=np.zeros((200,200,4),np.uint8)
        cv2.circle(tile,(100,100),98,(255,255,255,255),-1)
        cv2.circle(tile,(100,128),49,(20,20,230,255),10)
        cv2.putText(tile,"30",(70,143),0,1.45,(8,8,8,255),4)
        cv2.putText(tile,"ZONE",(46,54),0,1.3,(8,8,8,255),4)
        self.assertFalse(is_single_sign(tile))
        cv2.circle(tile,(100,100),98,(255,255,255,255),-1)
        cv2.circle(tile,(100,100),87,(20,20,230,255),16)
        cv2.putText(tile,"30",(45,126),0,2.6,(8,8,8,255),7)
        self.assertTrue(is_single_sign(tile))

    def test_color(self):
        source=np.full((80,80,3),(52,36,146),dtype=np.uint8)
        base=np.full_like(source,(41,68,206))
        base[20:50]=242
        result=pigment(source,base,np.ones((80,80),bool))
        self.assertLess(result[0,0,2],base[0,0,2])
        self.assertTrue(np.array_equal(base[20:50],result[20:50]))

    def test_geometry(self):
        a=np.full((128,128,3),110,np.uint8)
        for n in (3,4,6,8,96):
            theta=np.arange(n)*2*np.pi/n
            pts=np.stack([64+48*np.sin(theta),64+48*np.cos(theta)],axis=1)
            b=a.copy()
            cv2.fillConvexPoly(b,np.int32(pts),(66,90,180))
            mask=(a!=b).any(2)
            c=_surface(a,b,mask,12)
            self.assertTrue(np.array_equal(c[~mask],a[~mask]))
            self.assertTrue(np.any(c[mask]!=b[mask]))

    def test_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            job="walk_20260101_120000"
            d=root/job
            (d/"annotations").mkdir(parents=True)
            (d/"summary.json").write_text(json.dumps(dict(module="TSR",type="render",from_detect="a"*10)))
            progress=d/(job+"_progress.json")
            progress.write_text('{"phase":"running","alive":true}')
            with self.assertRaises(ValueError):_remove_legacy(job,root)
            progress.write_text('{"phase":"done","alive":false}')
            source=d/"source.jpg"
            source.touch()
            with self.assertRaises(ValueError):_remove_legacy(job,root)
            self.assertTrue(progress.exists())
            source.unlink()
            _remove_legacy(job[5:],root)
            self.assertFalse(d.exists())

    def test_pool(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            source=root/"original.jpg"
            source.touch()
            key="RO_BACK_"+"a"*32+"_"+"b"*12
            file=root/(key+".json")
            rec=dict(pool_id=key,source_job="a"*32,country="RO",review_only=True,
                     items=[str(source)],revision=dict(job="a"*32,labels_sha256="c"*64))
            file.write_text(json.dumps(rec))
            with self.assertRaises(ValueError):_remove_legacy(key,root)
            rec["revision"]["labels_sha256"]="b"*64
            file.write_text(json.dumps(rec))
            _remove_legacy(key,root)
            self.assertTrue(source.exists())
            self.assertFalse(file.exists())

    def test_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            p=root/"fine35-2.sqlite3"
            con=sqlite3.connect(p)
            con.execute("create table metadata(name text,value text)")
            binding=dict(job="a",classes=list(range(35)),review_only=True,detector="sig")
            con.executemany("insert into metadata values(?,?)",[("binding",json.dumps(binding)),("progress",'{"completed":true}')])
            con.commit()
            con.close()
            state=dict(config=dict(tsr_route=dict(sha256="sig")))
            _verify_screen_extras(root,"a",state,[p])
            with self.assertRaises(ValueError):_verify_screen_extras(root,"b",state,[p])
