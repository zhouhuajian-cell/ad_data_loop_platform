"""Run in the Linux detection environment with tools/ on PYTHONPATH."""
import os
import json
import sys
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
try:
    import run_tsr_detect_pool as stream
    import tsr_clean as c
    import numpy as np
except ModuleNotFoundError as exc:
    if exc.name not in ("cv2", "numpy", "fcntl"):
        raise
    raise unittest.SkipTest("requires detector venv and PYTHONPATH=tools")


class CleaningTests(unittest.TestCase):
    def test_night_fallback_checks_full_frame_coordinates(self):
        im = np.zeros((720,1280,3), dtype=np.uint8)
        detector = Mock()
        crop, full = Mock(), Mock()
        crop.boxes.data.cpu.return_value.tolist.return_value = []
        full.names = {0: "warning"}
        full.boxes.data.cpu.return_value.tolist.return_value = [[620,400,680,460,.8,0]]
        detector.predict.side_effect = [[crop], [full]]
        hit = c.local_confirmation(detector, im, "warning", [620,400,680,460], True)
        self.assertEqual(hit["confirmation"], "night_full_1280")
        self.assertEqual(hit["local_iou"], 1)
        self.assertIs(detector.predict.call_args.args[0], im)
        self.assertEqual(detector.predict.call_args.kwargs["imgsz"], 1280)

    def test_pole_crosses_sign_but_interior_symbol_does_not(self):
        image = np.zeros((60,60,3), np.uint8)
        image[:,:,2] = 180
        image[10:50,26:34] = 100
        self.assertFalse(c.pole_across_face(image))
        image[:,26:34] = 100
        self.assertTrue(c.pole_across_face(image))

    def test_night_requires_same_object_and_preserves_source(self):
        im = np.random.RandomState(1).randint(0, 256, (480,640,3), dtype=np.uint8)
        original = im.copy()
        detector = Mock()
        result = Mock()
        result.names = {0: "warning", 1: "signal"}
        detector.predict.return_value = [result]
        bounds = [60,60,96,96]
        with patch.object(c, "std_shape", return_value="triangle"):
            self.assertEqual(c.assess(im, "warning", .42, bounds, detector)[1], "confidence")
            for score, cls, shift in ((.64,0,0),(.90,1,0),(.90,0,20),(.90,0,0)):
                result.boxes.data.cpu.return_value.tolist.return_value = [
                    [60+shift,60,96+shift,96,score,cls]]
                box, reason = c.assess(im, "warning", .42, bounds, detector, night=True)
                if cls or shift or score < .65:
                    self.assertEqual(reason, "local_mismatch")
                else:
                    self.assertEqual(box["local_iou"], 1.)
                    self.assertEqual(box["confidence"], .42)
            np.testing.assert_array_equal(im, original)

    def test_central_occlusion_and_signal_cannot_be_rescued(self):
        im = np.random.RandomState(1).randint(0, 256, (480,640,3), dtype=np.uint8)
        model = Mock()
        mask = np.zeros((60,60), np.uint8)
        mask[15:45,15:45] = 255
        with patch.object(c, "detect_occluder", return_value=(mask, {"occluder_ratio": .25})), patch.object(c, "std_shape", return_value="triangle"):
            self.assertEqual(c.assess(im, "warning", .8, [30,30,90,90], model, True)[1], "occlusion")
            self.assertEqual(c.assess(im, "signal", .8, [30,30,90,90], model, True)[1], "class")
            model.predict.assert_not_called()

    def test_reject_bad_geometry_and_weak_boxes(self):
        im = np.zeros((480, 640, 3), np.uint8)
        box = [50, 50, 125, 125]
        for label, conf, bounds, reason in [
            ("signal", .99, box, "class"), ("warning", .64, box, "confidence"),
            ("warning", .95, [50, 50, 89, 89], "geometry"),
            ("warning", .95, [0, 0, 90, 90], "clipped"), ("warning", .95, box, "blur")
        ]:
            self.assertEqual(c.assess(im, label, conf, bounds)[1], reason)

    def test_occlusion_fails_closed(self):
        im = np.random.RandomState(1).randint(0, 256, (480, 640, 3), dtype=np.uint8)
        for info in ({"skipped": "no_body"}, {"occluder_ratio": .20}):
            with patch.object(c, "detect_occluder", return_value=(None, info)), patch.object(c, "std_shape", return_value="triangle"):
                self.assertEqual(c.assess(im, "warning", .95, [50,50,100,100])[1], "occlusion")

    def test_render_must_match_original_sign_and_pass_qc(self):
        frame = dict(path="a", boxes=[dict(label="warning", box=[10,20,80,90])])
        obj = dict(orig_class="warning", source_bbox=[10,20,80,90], material="a.png", shape="triangle")
        check = dict(object_index=0, status="passed", pixel_check=dict(passed=True),
                     model_check=dict(confidence=.8, iou=.9))
        rec = dict(source_path="a", quality=dict(passed=True, objects=[check]), tsr_build=dict(core_sha256="sha"), objects=[obj])
        self.assertEqual(len(c.verified_boxes(frame, rec)), 1)
        for bad in [dict(source_path="b"), dict(quality=dict(passed=False)),
                    dict(objects=[dict(obj, source_bbox=[30,40,100,110])]),
                    dict(objects=[dict(obj, orig_class="signal")])]:
            self.assertFalse(c.verified_boxes(frame, dict(rec, **bad)))
        for key in ("confidence", "iou"):
            with patch.dict(check["model_check"], {key: .4}):
                self.assertFalse(c.verified_boxes(frame, rec))

    def test_project_filters_and_interleaving(self):
        with tempfile.TemporaryDirectory() as d:
            db = os.path.join(d, "m.db")
            con = sqlite3.connect(db)
            con.executescript("""
            CREATE TABLE projects(id, name, display_name);
            CREATE TABLE assets(id INTEGER PRIMARY KEY, project_id, image_path, ai_tags, final_tags, detections);
            INSERT INTO projects VALUES(1,'p','P');
            INSERT INTO assets VALUES(1,1,'img','test','',''),(2,1,'other','','',''),(3,2,'test','','','');
            ALTER TABLE assets ADD COLUMN asset_id;
            UPDATE assets SET asset_id=id;
            """)
            con.close()
            with patch.object(stream, "MINING_DB", db):
                self.assertEqual([f["path"] for f in stream._iter_mining_candidates("P", 2, "test")], ["img"])
                with self.assertRaises(ValueError):
                    list(stream._iter_mining_candidates("bad", 2))
        with patch.object(stream.os, "walk", return_value=[("dir", [], ["%03d.jpg"%i for i in range(200)])]):
            seq = [int(f["name"][:-4]) for f in stream._iter_raw_dir_candidates("dir", 2)]
        self.assertEqual(sorted(seq), list(range(200)))
        self.assertGreater(seq[1], 1)

    def test_strict_switch(self):
        self.assertTrue(c.mb._strict_tsr(dict(module="TSR",require_tsr=True)))
        for p in [dict(module="GND"),dict(module="OBJ"),dict(require_tsr=False),dict(auto_tsr_detect=False)]:
            self.assertFalse(c.mb._strict_tsr(p))

    def test_shortfall_never_becomes_fake_progress(self):
        with tempfile.TemporaryDirectory() as d, patch.object(c.mb, "POOLS_DIR", d):
            pool = dict(pool_id="TEST", state="done", target_frames=4,
                        frame_count=3, tsr_policy={"version": 1})
            Path(d, "TEST.json").write_text(json.dumps(pool), encoding="utf8")
            result = c.mb.list_clean_tasks_for_summary()[0]
            self.assertEqual((result["done"], result["frames"]), (3, 4))
            self.assertFalse(c.mb.start_tsr_detect_pool("TEST")["ok"])


if __name__ == "__main__":
    unittest.main()

