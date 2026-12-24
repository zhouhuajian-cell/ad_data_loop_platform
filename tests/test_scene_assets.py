import sys
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from PIL import Image
import shutil

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import clip_flow
import scene_source
import scene_search
import scene_jobs
import scene_assets
import model_feedback
import perception_engine


class Model:
    identity="production@test"
    def __init__(self):
        self.capabilities=dict(objects="obj1",vectors="vec1",ground="ground1")
        self.detected=self.encoded=self.grounded=0

    def objects(self,images):
        self.detected+=len(images)
        return [[dict(label=k,box=box,score=.9) for k,box in (
            ("person",[.1,.2,.35,.72]),("truck",[.42,.35,.58,.62]))] for _ in images]

    def vectors(self,images):
        self.encoded+=len(images)
        return [[1.,0.] for _ in images]

    def texts(self,queries):
        return [[1.,0.]]+[[0.,1.]]*(len(queries)-1)

    def __call__(self,im,labels):
        self.grounded+=1
        return [dict(label=next(iter(labels)),score=.8,box=[8,10,40,51])]


class AssetReuse(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name).resolve()
        self.media=self.root/"a"
        self.media.mkdir()
        for i in range(31):
            Image.new("RGB",(72,72),(20+i,42,72)).save(self.media/f"{i/10:.2f}.png")
        cfg=patch.object(clip_flow,"ROOT",self.root)
        cfg.start()
        self.addCleanup(cfg.stop)
        clip_flow.init()
        self.model=Model()
        self.project=self.index()

    def index(self):
        with patch.object(scene_source,"normalize",return_value=self.media):
            return scene_source.prepare(str(self.media),lambda *_:None)[0]

    def query(self,name,mode="indexed"):
        return scene_search.search_page(self.root,dict(project=self.project,query=name,mode=mode),ground=self.model)

    def test_repeat_move_increment_and_manual_decision(self):
        original=self.query("货车")
        hit,=original["items"]
        self.assertEqual(self.model.detected,31)
        self.assertEqual(self.model.encoded,3)
        with scene_jobs.transaction(self.root) as db:
            job=scene_jobs.create(db,self.root,dict(project=self.project,query="货车",mode="indexed"))
            scene_jobs.save_batch(db,scene_jobs.lookup(db,job),original,0,True)
        result=scene_jobs.handle(self.root,dict(job_action="raw_vote",job=job,ids=[hit["uid"]],label=original["label"],
                    evidence_revision=hit["evidence_revision"],decision="no",start=0,end=30,revision=0))
        self.assertTrue(result["ok"])
        scene_jobs.handle(self.root,dict(job_action="delete",job=job))
        self.assertEqual(len(model_feedback.latest(self.root,kind="raw_event")),1)
        self.assertEqual(model_feedback.latest(self.root,kind="event"),[])
        self.media=self.media.rename(self.root/"moved")
        self.assertEqual(self.index(),self.project)
        self.assertEqual(self.query("雨天行人","auto")["coverage"]["reused_environment"],2)
        moved,=self.query("货车")["items"]
        self.assertEqual(moved["uid"],hit["uid"])
        self.assertFalse(moved["focus"]["human"])
        self.assertTrue(clip_flow.thumbnail(hit["uid"],0))
        evidence=perception_engine.asset_evidence(self.root,hit["raw_ref"]["frames"][0],
                         "objects",hit["raw_ref"]["detector_version"])
        self.assertEqual(len(evidence),1)
        self.assertTrue(evidence[0]["review_only"])
        self.assertFalse(evidence[0]["training_eligible"])
        self.assertEqual(self.model.detected,31)
        self.assertEqual(self.model.encoded,3)
        duplicate=self.media/"extra"
        duplicate.mkdir()
        for f in self.media.glob("*.png"):
            shutil.copyfile(f,duplicate/f.name)
        self.assertEqual(self.index(),self.project)
        Image.new("RGB",(72,72),(124,55,48)).save(duplicate/"0.00.png")
        self.project=self.index()
        r=self.query("货车")
        self.assertEqual(len(r["items"]),2)
        self.assertEqual(self.model.detected,62)
        self.assertEqual(sum(h["focus"].get("human") is False for h in r["items"]),1)

    def test_capability_invalidation_and_explicit_refresh(self):
        self.query("叉车")
        self.query("叉车")
        self.assertEqual((self.model.detected,self.model.encoded,self.model.grounded),(31,3,7))
        self.model.capabilities["objects"]="obj2"
        self.query("摩托车")
        self.assertEqual((self.model.detected,self.model.encoded),(62,3))
        self.model.capabilities["vectors"]="vec2"
        self.query("雨天行人")
        self.assertEqual((self.model.detected,self.model.encoded),(62,6))
        self.query("叉车","raw")
        self.assertEqual((self.model.detected,self.model.encoded,self.model.grounded),(93,9,14))
        with closing(sqlite3.connect(self.root/"scene-assets.sqlite3")) as db:
            self.assertGreater(db.execute("SELECT count(*) FROM predictions WHERE label='truck'").fetchone()[0],0)
            db.execute("UPDATE cache SET payload=x'01' WHERE capability='objects'")
            db.commit()
        self.query("货车")
        self.assertEqual(self.model.detected,124)

    def test_content_replacement_cannot_reuse_stale_key(self):
        self.query("货车")
        Image.new("RGB",(72,72),(0,0,0)).save(self.media/"0.00.png")
        with self.assertRaises(ValueError):
            self.query("货车")
        self.assertNotEqual(self.index(),self.project)
