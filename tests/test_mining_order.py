"""Ordering is per task, before pagination, with immutable input rows."""
from pathlib import Path
import json
import sqlite3
import struct
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import mining_order as order


def row(name,score,**flags):
    return dict(path=name,sha256=name,score=score,hits=[dict(label="锥桶",score=score,**flags)])


class Order(unittest.TestCase):
    def test_priority_and_filtered_score(self):
        a=row("a",.23,priority=True)
        b=row("b",.90,expanded=True)
        c=row("c",.99,priority=False)
        d=row("d",.58,priority=True,expanded=True)
        b["hits"].append(dict(label="路桩",priority=True,score=.11))
        rows=[c,b,a,d]
        orig=json.dumps(rows)
        def names(mode,label=""):
            return [r["path"] for r in order.frames(rows,mode,label)]
        self.assertEqual(names("priority"),["b","d","a","c"])
        self.assertEqual(names("priority","锥桶"),["d","a","b","c"])
        self.assertEqual(names("score_desc"),["c","b","d","a"])
        self.assertEqual(names("score_asc"),["a","d","b","c"])
        self.assertEqual(order.frames(rows,"score_asc","路桩")[0]["display_score"],.11)
        self.assertEqual(orig,json.dumps(rows))
        with self.assertRaises(ValueError):names("nope")

    def test_frame_numbers_timestamps_and_native_vin(self):
        def file(name,i):return name+order.REF+"v1/"+str(i)+"/thumb.jpg"
        paths=[file("segment10.mp4",1),file("segment2.mp4",10),file("segment2.mp4",2)]
        rows=[row(p,.5) for p in paths]
        self.assertEqual([r["path"] for r in order.frames(rows,"time_asc")],list(reversed(paths)))
        self.assertEqual(order.filename_time("3_1789500000123_13_0.jpg"),1789500000123000000)
        self.assertEqual(order.filename_time("1789500000.123.jpg"),1789500000123000000)
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"time.db"
            with sqlite3.connect(db) as c:
                c.execute("CREATE TABLE timeline(path,stamp,times)")
                for name,t in (("x.vin",30),("y.vin",5)):
                    c.execute("INSERT INTO timeline VALUES(?,?,?)",(name,"v1",struct.pack("<Q",1789500000000000000+t)))
            c.close()
            rows=[row(file(p,0),.5) for p in ("x.vin","y.vin")]
            self.assertEqual(order.frames(rows,"time_asc",clock=order.Timeline(db))[0]["path"],rows[1]["path"])
            self.assertEqual(order.frames(rows,"time_desc",clock=order.Timeline(db))[0]["path"],rows[0]["path"])

    @unittest.skipUnless(sys.platform.startswith("linux"),"Linux scene store")
    def test_clip_scope(self):
        import scene_clip_view as view
        c=sqlite3.connect(":memory:")
        self.addCleanup(c.close)
        c.execute("CREATE TABLE clips(id,video,start)")
        c.executemany("INSERT INTO clips VALUES(?,?,?)",[("x","v2.mp4",5),("y","v2.mp4",1),("z","v10.mp4",0)])
        hits=[dict(uid=k,keyframe=0,focus=dict(rank=n,priority=k=="y")) for k,n in zip("xyz",[.6,.1,.8])]
        for mode,want in (("priority","yzx"),("score_asc","yxz"),("score_desc","zxy"),("time_asc","yxz"),("time_desc","zxy")):
            view.bind(c,dict(sort=mode,hits=hits,tier="all"))
            self.assertEqual("".join(r[0] for r in c.execute("SELECT uid FROM scene_members ORDER BY position")),want)
            c.execute("DROP TABLE scene_members")
