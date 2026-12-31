"""Clip evidence routing and recovery, without model weights or a GPU."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import clip_evidence as evidence
import clip_production_rules as production
import perception_engine as engine
import tsr_country


class ClipRouting(unittest.TestCase):
    def setUp(self):
        table = tsr_country.RouteTable.__new__(tsr_country.RouteTable)
        table.entries = {
            cc: SimpleNamespace(pin=cc+"-pin", evaluation=False,
                                data={"routes": {cc: {"detector": detector}}})
            for cc, detector in (("BR", "v4"), ("TH", "v4"), ("SK", "v3"))
        }
        self.bundle = table
        active = patch.object(tsr_country, "active_release", return_value=table)
        self.active = active.start()
        self.addCleanup(active.stop)
        self.miner = Mock(release=table)
        factory = patch.object(engine, "traffic_sign_miner", return_value=self.miner)
        self.factory = factory.start()
        self.addCleanup(factory.stop)
        self.im = np.full((100, 200, 3), [5, 20, 135], dtype=np.uint8)

    def test_no_guess_or_unapproved_route(self):
        sources = ["a.jpg", "/RO/a.jpg", "/SK/a.jpg", "/FR/a.jpg", "/BR/TH/a.jpg"]
        self.assertEqual(evidence.sign_routes(sources), [None]*len(sources))
        self.bundle.entries["BR"].evaluation = True
        self.assertEqual(evidence.sign_routes(["/BR/a.jpg"]), [None])
        self.active.return_value = None
        self.assertEqual(evidence.sign_routes(["/TH/a.jpg"]), [None])
        self.factory.assert_not_called()

    def test_batch_routes_empty_hits_and_cache_identity(self):
        def predict(images, cc):
            self.assertEqual(len(images), 1)
            self.assertEqual(images[0].getpixel((0, 0)), (135, 20, 5))
            if cc == "TH":
                return [[]]
            return [[dict(tsr_release="BR-pin", score=.75, tsr_class="warning",
                          box=[20, 30, 80, 55], fine_code="Warning_Child")]]
        self.miner.match.side_effect = predict
        detector = evidence.Detector.__new__(evidence.Detector)
        detector.batch = 3
        detector.models = [["object"], ["sign"]]
        detector.workers = ThreadPoolExecutor(max_workers=1)
        self.addCleanup(detector.close)
        detector.obj, detector.tsr = "object", "legacy"
        detector.signs = evidence.ClipSigns()
        detector.read_versioned = lambda path: (self.im, [1, 2], path)
        detector._detect = Mock(side_effect=lambda name, imgs, *args:
                                [[dict(label=name)] for _ in imgs])
        with patch.object(evidence.visual, "enabled", return_value=False):
            result = detector.run(["/BR/a", "/SK/b", "/TH/c", "/BR/d"])
        self.factory.assert_called_once_with(dict(expand=False, confidence=.35))
        self.assertEqual(self.miner.match.call_count, 3)
        self.assertEqual([len(c.args[1]) for c in detector._detect.call_args_list
                          if c.args[0] == "legacy"], [1])
        a, b, c, d = result["frames"]
        self.assertEqual(a["signs"][0]["label"], "warning")
        self.assertEqual(a["signs"][0]["box"], [.1, .3, .4, .55])
        self.assertEqual(a["signs"][0]["fine_code"], "Warning_Child")
        self.assertEqual(d["signs"], a["signs"])
        self.assertEqual(b["signs"], [dict(label="legacy")])
        self.assertNotIn("tsr_v4", b)
        self.assertEqual(c["signs"], [])
        self.assertEqual(c["tsr_v4"], ["TH", "TH-pin"])
        self.assertEqual(result["models"][2:], [["tsr-v4", "BR", "BR-pin"], ["tsr-v4", "TH", "TH-pin"]])
        self.assertEqual(evidence.detection_models(detector.models, [None]), detector.models)
        self.assertNotEqual(evidence.detection_models(detector.models, [("BR","BR-pin")]),
                            evidence.detection_models(detector.models, [("BR","new")]))

    def test_release_mismatch_fails_closed(self):
        signs = evidence.ClipSigns()
        with self.assertRaises(ValueError):
            signs.predict(self.im, ("BR", "old"))
        self.miner.match.assert_not_called()
        self.miner.match.return_value = [[dict(expanded=True)]]
        with self.assertRaises(ValueError):
            signs.predict(self.im, ("BR", "BR-pin"))

    def test_legacy_detector_keeps_original_interface(self):
        detector = evidence.Detector.__new__(evidence.Detector)
        with patch.object(engine, "detector", return_value="legacy") as load:
            self.assertEqual(detector.tsr, "legacy")
            self.assertEqual(detector.tsr, "legacy")
            load.assert_called_once_with(evidence.SIGN_MODEL)

    def test_mixed_recovery_keeps_legacy_crops_on_their_own_frames(self):
        self.miner.match.return_value = [[]]
        paths = ["/SK/a", "/SK/b", "/BR/c", "/BR/d", "/RO/e", "/BR/f"]
        frames = [dict(index=i, path=path, objects=[], signs=[], readable=True)
                  for i, path in enumerate(paths)]
        segmenter = Mock(names={0: "road"})
        segmenter.semantic_masks.side_effect = lambda imgs: [np.zeros((8, 8), np.uint8) for _ in imgs]
        service = production.Recovery(None, segmenter)
        service.classifier = service.panel_detector = object()
        service.sign_model = object()
        summary = dict(confirmed=dict(road_shape=["直路"], junction=["无路口"]))
        with patch.object(production.motion, "assess_camera_tracks", return_value={}), \
                patch.object(production, "has_native_annotations", return_value=False), \
                patch.object(production, "release_record", return_value={}), \
                patch.object(production.visual, "sign_tiles", return_value={}) as tiles, \
                patch.object(production.visual, "original", return_value=self.im), \
                patch.object(production.crops, "sign_crops", return_value=({}, {})), \
                patch.object(production.panels, "novel_tracks", return_value={}), \
                patch.object(production.panels, "recover", return_value={}) as panels:
            service.analyze({}, {"frames": frames}, summary, {"verified": {}})
        self.assertEqual([c.args[1] for c in self.miner.match.call_args_list], ["BR"]*3)
        self.assertEqual(tiles.call_args.args[2], [0, 1, 4])
        self.assertEqual([f["index"] for f in panels.call_args.args[2]["frames"]], [0, 1, 4])

    def test_recovery_cannot_restore_rejected_ad(self):
        self.miner.match.return_value = [[]]
        frames = [dict(index=i, path=f"/BR/{i}.jpg", objects=[], signs=[],
                       tsr_v4=["BR","BR-pin"], readable=True) for i in range(6)]
        segmenter=Mock(names={0:"road"})
        segmenter.semantic_masks.side_effect=lambda imgs: [np.zeros((8,8), np.uint8) for _ in imgs]
        service=production.Recovery(None,segmenter)
        service.classifier=object()
        summary=dict(confirmed=dict(road_shape=["直路"],junction=["无路口"]))
        standalone=dict(frames=[1,2],boxes=[[0,0,.1,.1]]*2)
        with patch.object(production.motion,"assess_camera_tracks",return_value={}), \
                patch.object(production,"has_native_annotations",return_value=False), \
                patch.object(production,"release_record",return_value={}), \
                patch.object(production.visual,"sign_tiles",side_effect=AssertionError), \
                patch.object(production.visual,"original",return_value=self.im), \
                patch.object(production.crops,"sign_crops",return_value=({"指路标志":[standalone]},{})), \
                patch.object(production.panels,"Detector",side_effect=AssertionError), \
                patch.object(engine,"detector",side_effect=AssertionError):
            result=service.analyze({}, {"frames":frames}, summary, {"verified":{}})
        self.assertEqual(self.miner.match.call_count,6)
        self.assertEqual(result["sign_tracks"],{})
        self.assertEqual(result["candidate_tracks"],{})


if __name__ == "__main__":
    unittest.main()
