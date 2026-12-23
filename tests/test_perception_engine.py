"""Invariants for shared model ownership, job isolation and release selection."""
import ast
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import bump_router
import bump_stream
import perception_engine as engine
import perception_pipeline as core
import perception_rpc as rpc
import perception_runtime
from perception_server import Engine


class EngineContract(unittest.TestCase):
    def test_model_ownership(self):
        allowed = {"perception_server", "perception_specialists", "perception_legacy",
                   "perception_engine", "perception_pose", "perception_prompt",
                   "perception_trt", "perception_rpc", "perception_visual",
                   "perception_gnd", "perception_lane_fork", "bump_router", "train_gnd_seg"}
        for module in set(core.COMPONENTS) - allowed:
            tree = ast.parse((TOOLS/(module+".py")).read_text(encoding="utf-8-sig"))
            # Explicit offline CLI replay and the warm-start branch used by
            # train_lane_multitask accept arbitrary experimental checkpoints.
            offline = set()
            for fn in tree.body:
                if isinstance(fn, ast.FunctionDef):
                    if (module, fn.name) == ("lane_instances","replay"):
                        offline.update(ast.walk(fn))
                    if (module, fn.name) == ("lane_multitask","network"):
                        for branch in fn.body:
                            if isinstance(branch,ast.If) and getattr(branch.test,"id",None)=="init":
                                offline.update(ast.walk(branch))
            for node in ast.walk(tree):
                if node in offline:
                    continue
                if isinstance(node, ast.ImportFrom):
                    self.assertNotEqual(node.module, "perception_rpc", module)
                    if node.module == "ultralytics":
                        self.assertFalse({"YOLO", "YOLOE", "SAM"} & {n.name for n in node.names}, module)
                if isinstance(node, ast.Call) and isinstance(node.func,ast.Attribute):
                    src = getattr(node.func.value, "id", "")
                    self.assertNotEqual((src, node.func.attr), ("torch","load"), module)
                    if node.func.attr == "from_pretrained":
                        self.assertFalse("Model" in src or "Generation" in src, module)

    def test_manifest(self):
        snapshot = core.manifest()
        ops = [op for group in snapshot["capabilities"].values() for op in group]
        self.assertEqual(len(ops), len(set(ops)))
        self.assertEqual(len(core.COMPONENTS),len(set(core.COMPONENTS)))
        self.assertEqual(engine.runtime_info()["build"], core.release_id())
        self.assertIn("bump_scores", ops)
        self.assertIn("fork_heat", ops)
        self.assertIn("sign_shape", ops)

    def test_asset_change_and_profile(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/"fork.pt"
            path.write_bytes(b"first")
            with patch.dict(os.environ, UE5_LANE_FORK_WEIGHTS=str(path)):
                frozen = dict(specialists=core.specialist_snapshot())
                with patch.object(core, "manifest", return_value=frozen):
                    self.assertEqual(core.checked_path("UE5_LANE_FORK_WEIGHTS"), str(path))
                    path.write_bytes(b"replacement")
                    with self.assertRaises(RuntimeError):
                        core.checked_path("UE5_LANE_FORK_WEIGHTS")
                    with patch.dict(os.environ, UE5_GND_TRIAL="1"), self.assertRaises(RuntimeError):
                        core.validate_profile()

    def test_untrusted_options(self):
        backend = Engine("cpu")
        with self.assertRaises(ValueError):
            backend.run("bump_scores", dict(weight="/tmp/unregistered.pt"), [])
        with self.assertRaises(ValueError):
            backend.run("fork_info", dict(path="a.jpg"), [])
        with self.assertRaises(ValueError):
            backend.run("bump_scores", {}, [np.zeros((1,224,160,3), np.uint8)])
        with self.assertRaises(ValueError):
            backend.run("marking_mask", {}, [np.ones((32,32,3), np.float32)])
        with self.assertRaises(RuntimeError):
            backend.run("sign_shape", {}, [np.ones((32,32,3), np.uint8)])
        self.assertEqual(len(backend.cache), 0)

    @patch.dict(os.environ, PERCEPTION_SOCKET="/private/engine.sock")
    def test_remote_router_history_is_private(self):
        meta = dict(specialists={"router":dict(sha256="digest")})
        with patch.object(core, "checked_path", return_value="router.pt"), \
             patch.object(core, "manifest", return_value=meta), \
             patch.object(bump_router, "FeatureRouter", side_effect=AssertionError):
            a, b = bump_router.Router("router.pt"), bump_router.Router("router.pt")
        window = [((0,0,10,10),Image.new("RGB",(10,10)))]
        with patch.object(engine,"bump_scores",side_effect=[
                np.array([[0.,0,0]]),np.array([[-2.,0,0]]),np.array([[-2.,0,0]])]):
            a.select("video/1/name",window)
            self.assertEqual(b.select("video/2/name",window), ([],0))
            self.assertEqual(a.select("video/2/name",window), (window,1))

    @patch.dict(os.environ, PERCEPTION_SOCKET="/private/engine.sock")
    def test_no_client_model_on_service_failure(self):
        with patch.object(rpc,"call",side_effect=RuntimeError("unavailable")), \
             patch.object(engine,"local_world", side_effect=AssertionError):
            self.assertIsInstance(engine.detector(core.WORLD, ["forklift"]), rpc.RemoteYOLO)
            self.assertIsInstance(engine.verifier(), rpc.RemotePose)
            self.assertIsInstance(engine.encoder(core.SIGLIP, "cpu", None), rpc.RemoteEncoder)
            with self.assertRaisesRegex(RuntimeError,"unavailable"):
                engine.sign_shapes([np.zeros((24,24,3),np.uint8)])

    def test_no_legacy_socket_injection(self):
        cfg = dict(mode="object", labels=["减速带"], directory="/data", stride=1, expand=True)
        with patch.dict(os.environ, {}, clear=True), patch.object(Path,"is_file",return_value=True):
            bump_stream.enable_installed_router(cfg)
            self.assertNotIn("PERCEPTION_SOCKET",os.environ)

    def test_sign_shape_alignment(self):
        crops = [np.full((14,15,3),i,np.uint8) for i in range(10)]
        def infer(op, batch):
            self.assertLessEqual(len(batch), rpc.MAX_BATCH)
            return dict(labels=[["circle",str(c[0,0,0])] for c in batch]), []
        with patch.object(engine,"_predict",side_effect=infer):
            self.assertEqual(engine.sign_shapes(crops, 12), [("circle",str(i)) for i in range(10)])
        with patch.object(engine,"_predict",return_value=(dict(labels=[]), [])), self.assertRaises(ValueError):
            engine.sign_shapes(crops, 2)

    def test_clip_description_consumer(self):
        import clip_pilot
        results = {"clips":{"a":{"_clip":{"sample_positions":[0],"frames":[{}]}}}}
        with patch.object(clip_pilot,"read_image",return_value=np.zeros((50,80,3),np.uint8)), \
             patch.object(engine,"clip_description",return_value='{"events":[]}') as call:
            clip_pilot.run_qwen([dict(id="a")], results)
        self.assertNotIn("qwen_error",results["clips"]["a"])
        self.assertEqual(results["clips"]["a"]["qwen_observed"],[])
        self.assertEqual(call.call_args.args[0][0].size,(80,50))

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux service runtime")
    def test_runtime_pins_build(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {}, clear=True):
            sock = perception_runtime.bind(temp)
            self.assertIn(core.release_id()[:20], sock.name)
            self.assertEqual(os.environ["PERCEPTION_REQUIRE_SERVICE"],"1")
            self.assertEqual(os.environ["PERCEPTION_BUILD"],core.release_id())
            Path(temp).chmod(0o755)
            with self.assertRaises(ValueError):
                perception_runtime.bind(temp)
