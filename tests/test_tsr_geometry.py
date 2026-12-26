from pathlib import Path
import sys
import sqlite3
import tempfile
import json
import unittest
from PIL import Image, ImageDraw

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/"tools"),str(root/"dashboard")]
from tsr_geometry import bounds,review_box
import tsr_generic_review as generic
from fine35 import attach


class Geometry(unittest.TestCase):
    def test_xml_vertices(self):
        attrs=dict(edgePts00X="150",edgePts00Y="0",edgePts01X="200",edgePts01Y="95",
                   edgePts02X="99",edgePts02Y="92")
        self.assertEqual(bounds(attrs),[99,0,200,95])
        self.assertEqual(bounds(attrs,190,92),[99,0,190,92])
        with self.assertRaises(ValueError):
            bounds(dict(attrs,edgePts02Y="nan"))

    def test_conservative_recovery(self):
        im=Image.new("RGB",(210,140),"gray")
        hit=dict(tsr_class="warning",box=[101,18,154,110])
        self.assertEqual(review_box(im,hit),hit["box"])
        ImageDraw.Draw(im).polygon([(101,20),(152,108),(50,108)],outline="red",width=7)
        self.assertLessEqual(review_box(im,hit)[0],52)
        self.assertEqual(review_box(im,dict(hit,tsr_class="speed_limit")),hit["box"])

    def test_sidecar_alignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            row=dict(sha256="abc",hits=[dict(box=[5,1,10,10],label="traffic sign",score=.91)])
            state=dict(config=dict(tsr_route=dict(sha256="det")))
            labels={str(i):str(i) for i in range(35)}
            db=sqlite3.connect(folder/"fine35-2.sqlite3")
            generic.setup(db,dict(job=folder.name,classes=labels,version="x",review_only=True,detector="det"))
            result=dict(fine_model="x",fine_code="2",review_box=[0,1,10,10])
            with db:
                db.execute("INSERT INTO predictions VALUES(?,?)",(generic.key(row),json.dumps([result])))
            db.close()
            changed=dict(sha256="abc",hits=[dict(box=[6,2,10,10],label="traffic sign")])
            attach(folder,state,[changed,row])
            self.assertEqual(state["fine35"]["classified"],1)
            self.assertEqual(row["hits"][0]["detector_box"],[5,1,10,10])
            self.assertEqual(row["hits"][0]["score"],.91)
            self.assertEqual(changed["hits"][0]["label"],"待细分")
