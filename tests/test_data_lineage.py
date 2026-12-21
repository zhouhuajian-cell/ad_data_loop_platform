import json
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from dashboard import clip_task_api

from tools import batch_walk, mining_bridge
from tools.delivery_precheck import delivery_precheck
from tools.task_provenance import load_pool_snapshot, write_provenance, verify_source_files, reconstruct_provenance


class DataLineageTests(unittest.TestCase):
    def test_gnd_submission_records_material_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clip = root / "input" / "clip"
            clip.mkdir(parents=True)
            (clip / "camera").mkdir()
            (clip / "camera" / "one.jpg").write_bytes(b"image")
            builtin_open = open
            def open_file(path, *args, **kwargs):
                if str(path).replace("\\", "/").endswith("/data/gnd_assets/lane_solid_white/tex.png"):
                    return io.BytesIO(b"texture")
                return builtin_open(path, *args, **kwargs)
            with patch.object(clip_task_api, "ROOT", str(root / "links")), \
                 patch.object(clip_task_api, "OUT", str(root / "out")), \
                 patch.object(clip_task_api, "versions", return_value={"gnd": "test"}), \
                 patch.object(clip_task_api.os.path, "isfile", return_value=True), \
                 patch.object(clip_task_api.os, "symlink"), \
                 patch.object(clip_task_api, "open", side_effect=open_file, create=True), \
                 patch.object(clip_task_api.subprocess, "Popen", return_value=SimpleNamespace(pid=123)):
                result = clip_task_api._start_gnd({"path": str(clip), "country": "FI", "mat": "lane_solid_white"},
                                                  {"path": str(clip), "camera": "camera", "frames": 2})
            data = json.loads((Path(result["out"]) / "provenance.json").read_text(encoding="utf-8"))
            self.assertEqual(data["source_path"], str(clip))
            self.assertEqual(data["assets"][0]["material"], "lane_solid_white")
            self.assertEqual(len(data["assets"][0]["texture_sha256"]), 64)
            verify_source_files(result["out"])
            (clip / "camera" / "new.jpg").write_bytes(b"new")
            with self.assertRaises(ValueError):
                verify_source_files(result["out"])

    def test_obj_submission_records_actual_source_and_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            clip = root / "input" / "clip"
            clip.mkdir(parents=True)
            (clip / "camera").mkdir()
            (clip / "camera" / "one.jpg").write_bytes(b"image")
            asset = {"uid": "car-1", "class": "car", "model_revision": "abc"}
            setup = {"body": {"path": str(clip), "module": "obj", "country": "FI"},
                     "placements": None, "selected": [asset], "asset": asset,
                     "uid": "car-1", "opacity_strength": 1.5, "mode": "follow_road",
                     "specs": [{"uid": "car-1", "class": "car", "motion": "straight"}]}
            with patch.object(clip_task_api, "ROOT", str(root / "links")), \
                 patch.object(clip_task_api, "OUT", str(root / "out")), \
                 patch.object(clip_task_api, "country_code", return_value="FI"), \
                 patch.object(clip_task_api, "inspect", return_value={"path": str(clip), "camera": "camera", "frames": 2, "first": "1"}), \
                 patch.object(clip_task_api, "build_obj_setup", return_value=setup), \
                 patch.object(clip_task_api, "versions", return_value={"obj": "test"}), \
                 patch.object(clip_task_api.os, "symlink"):
                result = clip_task_api.start({"path": str(clip), "module": "obj"}, defer=True)
            data = json.loads((Path(result["out"]) / "provenance.json").read_text(encoding="utf-8"))
            self.assertEqual(data["source_path"], str(clip))
            self.assertEqual(data["assets"], [{"uid": "car-1", "model_sha256": "abc"}])
            self.assertEqual(data["config"]["params"]["asset_id"], "car-1")

    def test_pool_snapshot_limits_input_and_records_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pools = root / "pools"
            pools.mkdir()
            image = root / "one.jpg"
            image.write_bytes(b"image")
            (root / "excluded.jpg").write_bytes(b"other")
            doc = {"state": "done", "module": "TSR", "country": "FI",
                   "frames": [{"path": str(image)}, {"path": str(image)}]}
            (pools / "CLEAN_TSR_TEST.json").write_text(json.dumps(doc), encoding="utf-8")
            with patch.object(mining_bridge, "POOLS_DIR", str(pools)):
                raw, _ = load_pool_snapshot("CLEAN_TSR_TEST", "TSR", "FI")
                with self.assertRaises(ValueError):
                    load_pool_snapshot("CLEAN_TSR_TEST", "OBJ", "FI")
            out = root / "out"
            out.mkdir()
            provenance = write_provenance(str(out), "FI_TEST", "TSR", str(root),
                                          {"limit": 2}, {"tsr": "test"}, "CLEAN_TSR_TEST", raw)
            self.assertEqual(batch_walk.load_manifest_images(str(out / "source_pool.json"), 100), [str(image)])
            self.assertEqual(json.loads((out / "provenance.json").read_text(encoding="utf-8")), provenance)
            verify_source_files(str(out))
            checksum_file = out / "source_files.json"
            original_checksums = checksum_file.read_bytes()
            checksum_file.write_bytes(original_checksums + b" ")
            with self.assertRaises(ValueError):
                verify_source_files(str(out))
            checksum_file.write_bytes(original_checksums)
            image.write_bytes(b"other")
            with self.assertRaises(ValueError):
                verify_source_files(str(out))
            image.unlink()
            with self.assertRaises(ValueError):
                batch_walk.load_manifest_images(str(out / "source_pool.json"), 100)
            checksum_file.unlink()
            with self.assertRaises(ValueError):
                verify_source_files(str(out))

    def test_historical_provenance_marks_evidence_as_reconstructed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "task.json").write_text(json.dumps({"module": "obj", "source": "/old/clip"}), encoding="utf-8")
            (root / "config.json").write_text(json.dumps({"params": {"count": 1}}), encoding="utf-8")
            record = reconstruct_provenance(tmp, "old-task")
            self.assertTrue(record["reconstructed"])
            self.assertFalse(record["source_content_verified"])
            self.assertEqual(record["source_path"], "/old/clip")
            self.assertNotIn("source_pool_sha256", record)

    def test_history_pages_do_not_overlap(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(mining_bridge, "POOLS_DIR", tmp):
            for i in range(105):
                path = Path(tmp) / ("CLEAN_%03d.json" % i)
                path.write_text(json.dumps({"state": "done"}), encoding="utf-8")
                os.utime(path, (1000 + i, 1000 + i))
            first = mining_bridge.list_clean_tasks_for_summary(0, 100)
            second = mining_bridge.list_clean_tasks_for_summary(100, 100)
            self.assertEqual((len(first), len(second)), (100, 5))
            self.assertFalse({r["job"] for r in first} & {r["job"] for r in second})

    def test_delivery_precheck_rejects_missing_or_invalid_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            job = Path(tmp) / "walk_FI_TEST"
            (job / "annotations").mkdir(parents=True)
            (job / "frame.jpg").write_bytes(b"\xff\xd8" + b"a" * 600)
            ann = job / "annotations" / "frame.json"
            ann.write_text(json.dumps({"image": "frame.jpg", "width": 10, "height": 10,
                                       "objects": [{"bbox": [1, 1, 5, 5]}]}), encoding="utf-8")
            self.assertFalse(delivery_precheck("FI_TEST", tmp)[1]["pass"])
            from PIL import Image
            Image.new("RGB",(10,10)).save(job / "frame.jpg")
            self.assertTrue(delivery_precheck("FI_TEST", tmp)[1]["pass"])
            row = json.loads(ann.read_text())
            for box in ([0,0,float("nan"),5], [2,1,11,7], [1,1,1,3]):
                row["objects"] = [{"bbox": box}]
                ann.write_text(json.dumps(row),encoding="utf8")
                self.assertFalse(delivery_precheck("FI_TEST", tmp)[1]["pass"])
            row["objects"] = [{"bbox":[1,1,4,4],"id":0}]*2
            ann.write_text(json.dumps(row),encoding="utf8")
            self.assertFalse(delivery_precheck("FI_TEST", tmp)[1]["pass"])
            ann.write_text(json.dumps({"width": 10, "height": 10, "objects": []}), encoding="utf-8")
            self.assertFalse(delivery_precheck("FI_TEST", tmp)[1]["pass"])
            self.assertEqual(delivery_precheck("../invalid", tmp)[0], 400)


if __name__ == "__main__":
    unittest.main()
