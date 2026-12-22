"""Release and evidence contracts, without models or a production socket."""
import hashlib
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import perception_pipeline as core
import perception_rpc as rpc
import production_perception as production
from perception_server import Handler


class Release(unittest.TestCase):
    def test_single_release(self):
        versions=json.loads((ROOT/"dashboard/release_versions.json").read_text(encoding="utf8"))["versions"]
        self.assertEqual("perception-"+versions["perception"],core.RELEASE)
        self.assertEqual(versions["production_perception"],production.INTEGRATION_RELEASE)
        self.assertTrue(all(core.manifest()["code"].values()))
        self.assertEqual(len(core.release_id()),64)
        for stage in ("frame-clean","clip-context","tsr-output-qc","obj-render","gnd-render"):
            core.check_release(core.release_record(stage))

    def test_mismatch_before_scheduling(self):
        a,b=socket.socketpair()
        with a,b:
            rpc.send(a,dict(op="health",params={},build="stale"))
            Handler(b,None,None)
            self.assertIn("builds differ",rpc.receive(a)[0]["error"])
        with self.assertRaises(ValueError):
            core.check_release(dict(release=core.RELEASE,build="other"))

    def test_required_endpoint(self):
        with patch.dict(os.environ,PERCEPTION_SOCKET="",PERCEPTION_REQUIRE_SERVICE="1"):
            with self.assertRaises(RuntimeError):
                rpc.detector(core.OBJECT_MODEL)

    def test_bad_detection(self):
        frames=[np.zeros((20,30,3),np.uint8)]
        for row in ([0,0,31,5,.3,0],[2,1,2,9,.8,0],[1,1,5,8,float("nan"),0],
                    [0,0,4,9,.5,1],[0,0,4,9,.5,.2],[0,0,4,9,2,0]):
            with self.assertRaises(ValueError):
                rpc.validate_boxes(["sign"],[np.array([row])],frames)
        rpc.validate_boxes(["sign"],[np.empty((0,6))],frames)

    def test_cross_release_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            src=folder/"source_files.json"
            src.write_bytes(b'{"files":[{"path":"no image read"}]}')
            digest=hashlib.sha256(src.read_bytes()).hexdigest()
            prov=folder/"provenance.json"
            target=folder/"perception_evidence.json"
            production.write_json(prov,dict(source_files_sha256=digest))
            production.write_json(target,dict(frame_count=1,source_manifest_sha256=digest,
                                             perception_release=core.release_record("production-source")))
            production.bind_task_evidence(folder,target)
            self.assertEqual(production.verify_task_evidence(folder)["frame_count"],1)
            with patch.object(core,"release_id",return_value="new"), patch.object(production,"source_release",return_value={}):
                # Old evidence can be inspected, but must not be relabelled by a new renderer.
                self.assertEqual(production.verify_task_evidence(folder)["frame_count"],1)
                with self.assertRaisesRegex(ValueError,"release mismatch"):
                    production.task_evidence(folder)
            src.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,"source manifest changed"):
                production.verify_task_evidence(folder)
            target.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError,"snapshot missing or changed"):
                production.verify_task_evidence(folder)
