import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_sim_bridge as bridge


class BridgeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.job = self.base / ("a"*32)
        self.job.mkdir()
        self.raw = b"test"
        self.sha = hashlib.sha256(self.raw).hexdigest()
        self.source = self.base / "RO" / "file.jpg"
        self.source.parent.mkdir()
        self.source.write_bytes(self.raw)
        route = dict(policy=bridge.loop.VERSION+"+qc3-075-b2",sha256=bridge.loop.WEIGHT,
                     fusion_sha256=bridge.loop.POLICY,qc3_sha256=bridge.QC_SHA,qc3_cut=.75,qc3_iou=.5)
        self.cfg = dict(tsr_route=route,confidence=.35,mode="object")
        self.state = dict(id=self.job.name,state="review",config=self.cfg)
        self.hits = [dict(box=b,review_box=b,label=l,score=.97,cut=.89,country="RO",
                          fine_model="rc16sem-lite-v2",source=bridge.loop.VERSION,fine_conf=.83,
                          qc3_check=dict(matched=True,unavailable=False,confidence=.8,iou=.6))
                     for b,l in [([0,0,35,35],"Other"),([2,47,46,91],"max_speed")]]
        self.row = dict(path=str(self.source),sha256=self.sha,hits=self.hits,width=100,height=100)
        self.write("approved",[self.sha])
        self.flush()
        self.rules = dict(thresholds={},aliases={},existing=["RO"],generic=.89)
        self.patches = [
            patch.object(bridge.countries,"countries",return_value=dict(RO="Romania",AT="Austria")),
            patch.object(bridge.countries,"rules",return_value=self.rules),
            patch.object(bridge.countries,"REVIEWS",self.base),
            patch.object(bridge,"_attach",side_effect=self.attach),
            patch.object(bridge,"_geometry",return_value="circle"),
            patch.object(bridge,"_image",return_value=SimpleNamespace(shape=(100,100,3))),
            patch.object(bridge.loop,"BASE",self.base),
            patch.object(bridge,"FRAME_ROOT",self.base),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def write(self,key,data):
        (self.job/(key+".json")).write_text(json.dumps(data))

    def flush(self):
        self.write("config",self.cfg)
        self.write("status",self.state)
        self.write("rows",[self.row])

    def attach(self,folder,state,rows):
        state["fine35"]=dict(completed=True,errors=0,boxes=2,classified=2,
                             classes={"Other":"other","max_speed":"speed"},version="rc16sem-lite-v2")

    def plan(self,**kwargs):
        return bridge.build_candidates(self.job,"RO",**kwargs)

    def test_two_contracts_and_roundtrip(self):
        out=self.base/"out"
        summary=bridge.export(self.job,"RO",out)
        self.assertEqual(summary["eligible_boxes"],2)
        self.assertFalse((self.base/"jobs").exists())
        item,=bridge._read(out/"render-list.json")
        with patch.object(bridge.loop,"BASE",out):
            rec=bridge.loop.restore(item["stem"],item["path"],"RO",self.raw,SimpleNamespace(shape=(100,100)))
            bridge.countries.check_review(rec)
            self.assertEqual(rec["dets"][0]["class"],"Other")
            self.assertEqual(rec["model"],bridge.loop.VERSION)
            self.assertEqual(rec["usable"],2)
        pool=bridge._read(out/"pool.json")
        self.assertEqual([x["fine_code"] for x in pool["items"]],["Other","max_speed"])
        self.assertFalse(pool["training_eligible"])
        with self.assertRaises(FileExistsError):
            bridge.export(self.job,"RO",out)

    def test_approval_exclusion_and_held(self):
        self.write("approved",[])
        self.assertEqual(self.plan()["audit"][0]["reason"],"unapproved")
        self.write("approved",[self.sha])
        self.write("excluded",[self.sha])
        self.assertEqual(self.plan()["audit"][0]["reason"],"excluded")
        bridge._image.assert_not_called()

    def test_provenance_and_country(self):
        self.hits[0]["source"]="legacy"
        self.flush()
        self.assertFalse(self.plan()["records"])
        self.hits[0]["source"]=bridge.loop.VERSION
        self.flush()
        self.assertFalse(bridge.build_candidates(self.job,"AT")["records"])
        self.rules["existing"]=[]
        self.assertFalse(self.plan()["records"])
        self.cfg["tsr_route"]["qc3_sha256"]="wrong"
        self.flush()
        with self.assertRaises(ValueError):
            self.plan()

    def test_only_best_and_supported_boxes(self):
        tracks=dict(tracks=[dict(best=dict(row_index=0,hit_index=0))])
        plan=self.plan(tracks=tracks)
        self.assertEqual([d["usable"] for d in plan["records"][0]["dets"]],[True,False])
        self.hits[0]["qc3_check"]["matched"]=False
        self.flush()
        self.assertEqual(self.plan(tracks=tracks)["summary"]["qc3_hold"],1)
        self.assertEqual(self.plan()["summary"]["eligible_boxes"],1)
        with self.assertRaises(ValueError):
            self.plan(tracks={"tracks":[dict(best=dict(row_index=0,hit_index=5))]})

    def test_stale_review_or_overlay(self):
        bridge._attach.side_effect=None
        with self.assertRaises(ValueError):
            self.plan()
        bridge._attach.side_effect=self.attach
        bridge._image.side_effect=lambda row:self.write("excluded",[self.sha])
        with self.assertRaises(RuntimeError):
            self.plan()

    def test_rank_approved_observations_only(self):
        from copy import deepcopy
        self.state["tsr_tracks"]={"tracks":2}
        for i,hit in enumerate(self.hits):
            hit["tsr_track"]=dict(id=i,best=True,count=2)
        self.flush()
        other=deepcopy(self.row)
        other["sha256"]="c"*64
        for hit in other["hits"]:
            hit["tsr_track"]["best"]=False
        self.write("rows",[self.row,other])
        self.write("approved",[self.sha,other["sha256"]])
        a=self.plan(best_per_track=True)
        self.assertEqual(a["summary"]["eligible_boxes"],2)
        self.assertEqual(a["summary"]["same_track"],2)
        self.assertEqual(a["records"][0]["sha"],self.sha)
        self.write("excluded",[self.sha])
        b=self.plan(best_per_track=True)
        self.assertEqual(b["records"][0]["sha"],other["sha256"])
        self.assertEqual(b["summary"]["eligible_boxes"],2)

    def test_v2_geometry_minimum(self):
        self.hits[0]["box"]=self.hits[0]["review_box"]=[1,1,30,30]
        self.flush()
        plan=self.plan()
        self.assertEqual(plan["summary"]["eligible_boxes"],2)
        self.assertEqual(plan["summary"]["v2_slots"],1)
        self.assertEqual(plan["pool"]["items"][0]["fine_code"],"max_speed")

    def test_register_preserves_existing_sidecar(self):
        jobs=self.base/"jobs"
        jobs.mkdir()
        bridge.export(self.job,"RO",self.base/"out",register=True)
        file,=jobs.iterdir()
        original=file.read_bytes()
        bridge.export(self.job,"RO",self.base/"again",register=True)
        self.assertEqual(file.read_bytes(),original)
        file.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            bridge.export(self.job,"RO",self.base/"refused",register=True)
        self.assertEqual(file.read_bytes(),b"existing")
        self.assertFalse((self.base/"refused").exists())


if __name__=="__main__":
    unittest.main()
