import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

repo=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(repo/"tools"),str(repo/"dashboard")]
import frame_screen as screen
import bump_review_dispatch as dispatch
import frame_delivery as delivery
from perception_feedback import collect


@unittest.skipUnless(sys.platform.startswith("linux"),"Linux panel lock")
class Review(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)/"frame_screen"
        self.job="1"*32
        self.folder=root/self.job
        self.folder.mkdir(parents=True)
        self.cfg=dict(mode="object",labels=["锥桶","路桩"],directory="demo")
        self.rows=[]
        for i in range(19):
            image=self.folder/f"{i}.jpg"
            image.write_bytes(str(i).encode())
            self.rows.append(dict(path=str(image),sha256=screen.sha(image.read_bytes()),ext="jpg",
                                  hits=[dict(label=self.cfg["labels"][i%2])]))
        self.keys=[r["sha256"] for r in self.rows]
        for name,value in [("config",self.cfg),("rows",self.rows),("approved",[]),("excluded",[self.keys[-1]])]:
            screen.dump(self.folder/(name+".json"),value)
        for p in [patch.object(screen,"ROOT",root),
                  patch.object(screen,"status",return_value=dict(state="running",config=self.cfg))]:
            p.start()
            self.addCleanup(p.stop)

    def call(self,action,**opts):
        return dispatch.scheduled_command(screen,dict(action=action,id=self.job,**opts))

    def test_multiselect_export_cannot_label(self):
        keys=self.call("selection_keys")["keys"]
        self.assertEqual(len(keys),18)
        self.assertEqual(self.call("selection_keys",filter_label="锥桶")["keys"],keys[::2])
        with self.assertRaises(ValueError):
            self.call("export_selection",keys=self.keys,confirm=True)
        for mode in ("object","image"):
            screen.dump(self.folder/"config.json",dict(self.cfg,mode=mode))
            token=self.call("export_selection",keys=keys[:15],confirm=mode=="image")["token"]
            manifest=delivery.archive_rows(screen,self.folder,token)
            out=io.BytesIO()
            delivery.stream(screen,manifest,out)
            with zipfile.ZipFile(out) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(len(z.namelist()),16)
                self.assertFalse(json.loads(z.read("manifest.json"))["annotation_ground_truth"])
            self.assertEqual(collect(screen.ROOT),([],[]))
        screen.dump(self.folder/"excluded.json",keys[:1])
        with self.assertRaises(ValueError):
            delivery.archive_rows(screen,self.folder,token)

    def test_category_feedback_reversible(self):
        vote=dict(sha256=self.keys[0],label="锥桶",revision=0,decision="no")
        r=self.call("review_frame",**vote)
        self.assertEqual(collect(screen.ROOT)[0][0]["truth"],{"锥桶":0})
        self.assertEqual(screen.load(self.folder/"approved.json"),[])
        with self.assertRaises(ValueError):self.call("review_frame",**vote)
        self.call("review_frame",**dict(vote,decision="",revision=r["learning"]["锥桶"]["revision"]))
        self.assertEqual(collect(screen.ROOT),([],[]))
        with self.assertRaises(ValueError):self.call("review_frame",**dict(vote,label="货车"))
        self.cfg["validation_only"]=True
        with self.assertRaises(ValueError):self.call("review_frame",**vote)
