import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import clip_evidence
import frame_recall
import frame_screen
import perception_bump as bump
import perception_pipeline as core
import perception_scenarios as scenes
import production_perception as production


class SharedChecks(unittest.TestCase):
    def test_virtual_video_keeps_raw_pixels_but_checks_clip_jpeg(self):
        import bump_stream
        import io
        path = "/camera.mp4/.ad-ref-v1/abc/3/3.jpg"
        im = Image.fromarray(np.random.default_rng(8).integers(0, 256, (80,120,3), dtype=np.uint8))
        with Image.open(io.BytesIO(bump_stream.delivery_jpeg(im))) as view:
            digest = hashlib.sha256(np.asarray(view)[:,:,::-1].tobytes()).hexdigest()
        frame = dict(path=path, source_version=[5,7], source_sha256=digest)
        with patch.object(clip_evidence, "frame_version", return_value=[5,7]), \
             patch.object(bump_stream, "read", return_value=(im,dict(path=path,raw_video=True))):
            self.assertIs(bump._source(frame)[0], im)
            with self.assertRaisesRegex(ValueError, "content changed"):
                bump._source(dict(frame, source_sha256="wrong"))

    def test_mixed_rows(self):
        other = dict(label="路桩", box=[3, 5, 8, 14])
        rejected = dict(label="减速带")
        rows = [[other], [rejected]]
        model = SimpleNamespace(cfg=dict(labels=["路桩", "减速带"], expand=True))
        def verify(m, images, meta, predictions):
            predictions[1].clear()
        def supplement(m, images, targets, labels):
            self.assertEqual(labels, ["减速带"])
            self.assertEqual(len(targets), 1)
            targets[0].append(dict(label="减速带"))
        with patch("road_evidence.verify", verify), patch("bump_region.textured_strip", return_value=True), \
                patch("frame_recall.supplement", supplement):
            bump.verify(model, [Image.new("RGB", (80, 80))]*2, [dict(path="a"), dict(path="b")], rows)
        self.assertEqual(rows, [[other, dict(label="减速带")], []])

    def test_precision_boundary_requires_local_evidence(self):
        primary = np.array([[.164, .147]])
        secondary = np.array([[.183, .16525]])
        check = frame_recall.supported_region
        self.assertIsNone(check(primary, secondary, 0))
        self.assertIsNone(check(primary, secondary, 0, texture=lambda _: False))
        self.assertIsNotNone(check(primary, secondary, 0, texture=lambda _: True))
        self.assertIsNone(check(primary, secondary + [[0, .002]], 0, texture=lambda _: True))

    def test_clip_to_production(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = str(root / "input.jpg")
            Image.new("RGB", (200, 100)).save(path)
            frame = dict(index=0, readable=True, path=path, objects=[], signs=[],
                         source_version=clip_evidence.frame_version(path),
                         source_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest())
            hit = dict(label="减速带", score=.19, box=[20, 50, 160, 80], scale="wide")
            with patch.object(bump, "detect", return_value=[[hit]]) as detect:
                bump.attach([frame])
                summary = clip_evidence.summarize(dict(frames=[frame], policy="test", models=[]))
                self.assertEqual(summary["speed_bump_candidates"][0]["frame"], 0)
                self.assertNotIn("减速带", summary["confirmed"]["objects"])
                record = dict(frames=[frame], summary=summary, confirmed=summary["confirmed"], revision="v")
                evidence = production.complete_evidence([path], [record], False)
                self.assertEqual(detect.call_count, 1)
                production.write_json(root/"perception_evidence.json", dict(evidence=evidence))
                item = production.frame_evidence_lookup(root)[path]["speed_bumps"]
                self.assertEqual(item["candidates"][0]["box_norm"], [.1,.5,.8,.8])
                self.assertEqual(item["version"], bump.VERSION)
                self.assertEqual(item["build"], core.release_id())
                self.assertEqual(item["version"], "bump-fusion-"+json.loads(
                    (Path(__file__).resolve().parents[1]/"dashboard/release_versions.json").read_bytes()
                )["versions"]["bump_fusion"])
                with self.assertRaisesRegex(ValueError, "content changed"):
                    bump.attach([dict(frame, speed_bumps=None, source_sha256="stale")])

    def test_custom_bump_uses_specialist(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(frame_screen, "ROOT", Path(directory)), \
                patch.object(frame_screen, "start"):
            job = frame_screen.create(dict(mode="object", project="test", target="减速带", condition="夜晚"))
            self.assertEqual(job["config"]["labels"], ["减速带"])
            self.assertTrue(job["config"]["expand"])
            self.assertEqual(job["config"]["scene_condition"], "夜晚")


class Scenes(unittest.TestCase):
    @staticmethod
    def track(kind, box):
        return [dict(frame=i, raw_label=kind, box=box, rider_support=True) for i in range(3)]

    def test_moving_between_cars(self):
        cars = [self.track("car", [x,.4,x+.2,.8]) for x in (.2,.6)]
        person = [dict(frame=i, raw_label="person", box=[x,.42,x+.04,.76])
                  for i,x in enumerate((.41,.46,.51))]
        hits = scenes.candidates(cars+[person], None)
        self.assertEqual([h["code"] for h in hits], ["pr_between_nearby_car"])
        self.assertEqual(hits[0]["status"], "review")
        self.assertFalse(scenes.candidates(cars+[self.track("person",person[0]["box"])], None))

    def test_multiple_people_and_riders(self):
        tracks = [self.track(k,[x,.4,x+.05,.6]) for x in (.4,.55) for k in ("person","bicycle")]
        self.assertEqual({x["code"] for x in scenes.candidates(tracks, None)},
                         {"pr_ahead_car","rd_ahead_car"})
        self.assertFalse(scenes.candidates([track[:1] for track in tracks], None))
        for t in tracks:
            for det in t:
                det["rider_support"] = False
        self.assertEqual([h["code"] for h in scenes.candidates(tracks,None)], ["pr_ahead_car"])

    def test_night_relation(self):
        bike = self.track("motorcycle",[.47,.5,.53,.61])
        car = self.track("car",[.42,.35,.56,.5])
        self.assertFalse(scenes.candidates([bike,car],"白天"))
        self.assertFalse(scenes.candidates([bike,car],None))
        self.assertEqual(scenes.candidates([bike,car],"夜晚")[0]["code"],"motorcycle_back_veh")
        self.assertFalse(scenes.candidates([bike,self.track("car",[.1,.3,.25,.6])],"夜晚"))

    def test_snow_use_full_scene(self):
        verifier=Mock()
        verifier.verify.side_effect=[.85,.23]
        rows=[[dict(label="叉车")],[],[dict(label="自行车")]]
        scenes.verify_scene([Image.new("RGB",(1200,600))]*3,rows,"雪天",verifier)
        self.assertEqual(verifier.verify.call_count,2)
        self.assertEqual(verifier.verify.call_args.args[0].size,(1024,512))
        self.assertEqual(rows[0][0]["scene_condition"],"雪天")
        self.assertFalse(rows[2])
