from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import frame_screen as frame
import perception_engine as engine
import scene_quality
import scene_search
import tsr_mining as tsr
from test_scene_mining import example


class SignRoutes(unittest.TestCase):
    def test_aliases_and_constraints(self):
        for name in (*tsr.ALIASES, "TSR", "ＴＳＲ", "道路TSR"):
            self.assertTrue(tsr.is_sign(name))
            plan = engine.plan_scene(name)
            self.assertEqual(plan["tsr_route"], tsr.contract())
            self.assertEqual(plan["branches"][0]["targets"], [tsr.LABEL])
        self.assertEqual(engine.plan_scene("找出所有道路TSR")["tsr_route"], tsr.contract())
        branch = engine.plan_scene("夜间交通标志牌排除货车")["branches"][0]
        self.assertEqual(branch["exclude"], ["truck"])
        self.assertIn("time", branch["tags"])
        for name in ("减速带", "路桩", "锥桶", "前方大货车"):
            self.assertNotIn("tsr_route", engine.plan_scene(name))

    def test_new_frame_and_resume(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp, patch.object(frame, "ROOT", Path(tmp)), \
                patch.object(frame, "projects", return_value={}), patch.object(frame, "start"):
            for item in [dict(target="TSR"), dict(labels=["道路交通标识牌"])]:
                status = frame.create(dict(item, project="fixture", mode="object"))
                cfg = status["config"]
                self.assertEqual(cfg["detector"], "tsr_sign.pt")
                self.assertTrue(cfg["expand"])
                frame.check_tsr(cfg, status)
                with self.assertRaises(ValueError):
                    frame.check_tsr(dict(cfg, tsr_route={}), status)

    def test_screen_does_not_invoke_other_specialists(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp, patch.object(frame, "ROOT", Path(tmp)), \
                patch.object(frame, "projects",return_value={}), patch.object(frame,"start"):
            state=frame.create(dict(target="TSR",mode="object",project="fixture"))
            cfg=state["config"]
            cfg["per_second"]=True
            folder=frame.ROOT/state["id"]
            data=[(Image.new("RGB",(64,64)),dict(path="fixture",sha256="abc"))]
            miner=Mock()
            miner.match.return_value=[[dict(label="TSR",priority=True,score=.9,box=[2,3,30,29])]]
            with patch.object(frame,"inputs",return_value=iter(())), \
                    patch.object(frame,"prefetched",return_value=[data]), \
                    patch.object(engine,"traffic_sign_miner",return_value=miner), \
                    patch("road_feedback.refine",side_effect=AssertionError("wrong specialist")):
                frame._screen(folder,cfg,state,None)
            self.assertEqual(state["matched"],1)
            self.assertEqual(state["priority"],1)

    def test_cache_is_scoped_to_sign_detector(self):
        import scene_indexed
        svc = Mock(identity="production",capabilities={"ground":"constant","tsr":"v1"})
        clip = {"asset_clip":"example","tracks":[]}
        with patch.object(scene_indexed.assets,"Catalog") as catalog:
            db = catalog.return_value
            db.get.return_value = []
            def key(name, version):
                svc.capabilities["tsr"] = version
                scene_indexed.augment(None,clip,{name:name},svc,{"reused_ground":0},False,Mock())
                return db.get.call_args.args[-1]
            self.assertEqual(key("bollard","a"),key("bollard","b"))
            self.assertNotEqual(key(tsr.LABEL,"a"),key(tsr.LABEL,"b"))

    def test_model_mismatch_fails_closed(self):
        with patch.object(Path, "read_bytes", return_value=b"other"):
            with self.assertRaises(RuntimeError):
                engine.traffic_sign_miner()

    def test_primary_and_dual_supplement(self):
        miner = tsr.SignMiner.__new__(tsr.SignMiner)
        miner.engine, miner.cfg, miner.primary, miner.world, miner.prompt = Mock(), {}, Mock(), None, None
        miner.semantic = Mock()
        miner.semantic.match.return_value = [[dict(score=.8)]]
        miner.engine.ground.return_value = [dict(label=tsr.LABEL, score=.6, box=[10, 10, 40, 40])]
        primary = [10, 10, 40, 40, .8, 0]
        miner.predict = Mock(side_effect=[[[primary, primary], [[10,10,40,40,.9,5]], []],
                                          [[[10,10,40,40,.3,1]], [[50,50,90,90,.9,0]]]])
        result = miner.match([Image.new("RGB", (100,100))]*3)
        self.assertEqual([len(x) for x in result], [1,1,0])
        self.assertEqual(result[0][0]["tsr_class"], "speed_limit")
        self.assertTrue(result[0][0]["priority"])
        self.assertTrue(result[1][0]["expanded"])
        self.assertEqual(len(miner.predict.call_args_list[1].args[1]), 2)
        miner.semantic.match.assert_called_once()
        miner.semantic.match.return_value = [[]]
        self.assertEqual(miner.verify_expansion(Image.new("RGB",(64,64)), result[1]), [])
        miner.cfg = dict(expand=False)
        miner.predict = Mock(return_value=[[]])
        self.assertEqual(miner.match([Image.new("RGB", (100,100))]), [[]])

    def test_clip_raw_label_and_origin(self):
        for source in ("tsr_sign.pt","world+dino"):
            clip = example()
            plan = engine.plan_scene("TSR")
            service = Mock(return_value=[])
            service.signs.return_value = [dict(label=tsr.LABEL, score=.88, box=[5,5,40,40],source=source)]
            with patch.object(scene_search.ce,"read_matching_frame",return_value=np.zeros((100,100,3),np.uint8)):
                scene_search.augment(clip,{tsr.LABEL:tsr.LABEL,"bollard":"bollard"},service,{"grounded_frames":0})
            self.assertEqual(service.call_args.args[1], {"bollard":"bollard"})
            events = scene_search.language.language_events(clip,plan,set())
            self.assertTrue(events)
            focus = scene_quality.focus(clip,events[0],plan)
            self.assertEqual(focus["tsr_sources"], [source])
            self.assertEqual(focus["priority"],source=="tsr_sign.pt")


class PairedGate(unittest.TestCase):
    def test_missing_or_regressed_metrics(self):
        from score_tsr_routes import compare
        truth = {"a":True, "b":True, "c":False}
        old = {"a":[1], "b":[1], "c":[]}
        self.assertTrue(compare(truth,old,old)["passed"])
        self.assertFalse(compare(truth,old,dict(old,b=[]))["passed"])
        self.assertFalse(compare(truth,old,dict(old,c=[1]))["passed"])
        with self.assertRaises(ValueError):
            compare(truth,old,{"a":[1]})
