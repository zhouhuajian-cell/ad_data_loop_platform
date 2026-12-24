import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import clip_flow
import scene_jobs
import scene_source


class Sources(unittest.TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        self.media=self.root/"images"
        self.media.mkdir()
        for target,key,value in ((clip_flow,"ROOT",self.root),(scene_source,"ROOTS",(self.root.resolve(),))):
            guard=patch.object(target,key,value)
            guard.start()
            self.addCleanup(guard.stop)
        clip_flow.init()

    def test_native_index_reused_and_never_enqueues(self):
        for i in range(35):
            (self.media/f"{i/10:.2f}.jpg").write_bytes(b"index only")
        def build():
            with patch.object(scene_source,"normalize",return_value=self.media.resolve()):
                return scene_source.prepare(str(self.media),lambda *_:None)
        a=build()
        self.assertEqual(a[1:],(1,35,0))
        self.assertEqual(a,build())
        with clip_flow.db() as c:
            self.assertEqual(c.execute("select count(*) from clips").fetchone()[0],1)
            self.assertEqual(c.execute("select count(*) from evidence_queue").fetchone()[0],0)
        (self.media/"0.00.jpg").write_bytes(b"changed")
        self.assertNotEqual(a[0],build()[0])

    def test_paths(self):
        if os.name=="nt":
            self.skipTest("UNC mapping runs on Linux")
        with patch.object(Path,"is_dir",return_value=True),patch.object(scene_source,"ROOTS",("/mnt",)):
            for value in (r"\\192.168.20.206\Data_Platform\demo",r"Z:\demo","/mnt/Data_Platform/demo"):
                self.assertEqual(scene_source.normalize(value),Path("/mnt/Data_Platform/demo"))
        for value in ("",r"C:\Users\example",str(self.media)+"/../file","/etc/passwd",str(self.root)):
            with self.assertRaises(ValueError):
                scene_source.normalize(value)

    def test_no_partial_and_no_unrelated_deletion(self):
        with self.assertRaises(ValueError):
            scene_source.prepare(str(self.media),lambda *_:None)
        src=self.media/"video.mp4"
        src.write_bytes(b"original")
        db=self.root/"model-feedback.sqlite3"
        db.write_bytes(b"untouched")
        with scene_jobs.transaction(self.root) as c:
            for job,state in [("a"*32,"paused"),("b"*32,"done"),("c"*32,"running")]:
                c.execute("insert into jobs(id,spec,state,created,updated,total) values(?,'{}',?,0,9999999999,1)",(job,state))
                c.execute("insert into hits values(?,'clip',0,'{}')",(job,))
        def delete(*keys):
            return scene_jobs.handle(self.root,dict(job_action="delete",jobs=list(keys)))
        for key in ("c"*32,"clip:project","scene:"+"a"*32,"d"*32):
            with self.assertRaises(ValueError):
                delete("a"*32,key)
        self.assertEqual(len(delete("a"*32,"b"*32)["deleted"]),2)
        with scene_jobs.transaction(self.root) as c:
            self.assertEqual([r[0] for r in c.execute("select job from hits")],["c"*32])
            self.assertEqual([r[0] for r in c.execute("select id from jobs")],["c"*32])
        self.assertEqual(src.read_bytes(),b"original")
        self.assertEqual(db.read_bytes(),b"untouched")
