"""Offline CPU integration, isolated socket, no production queues or tag writes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))


def compare_specialists():
    import cv2
    import numpy as np
    from PIL import Image
    import perception_engine as engine
    import perception_pipeline as core
    from bump_router import Router
    from gnd_taxonomy import catalog
    from perception_lane_fork import ForkDetector
    from perception_gnd import RoadPaint
    from lane_topology import infer
    from perception_legacy import load_unet
    import torch

    cv2.setNumThreads(1)
    image = np.random.default_rng(113).integers(0, 256, (360, 640, 3), dtype=np.uint8)
    cv2.line(image, (130, 355), (300, 150), (255, 255, 255), 8)
    pil = Image.fromarray(image)
    windows = image[:320, :448].reshape(2, 160, 2, 224, 3).transpose(0,2,1,3,4).reshape(4,160,224,3)
    weights = core.checked_path("router")
    remote = Router(weights)
    assert remote.net is None
    scores = engine.bump_scores(windows)
    # The explicit offline reference is confined to this comparison process.
    from unittest.mock import patch
    with patch.object(core, "service_endpoint", return_value=""):
        local = Router(weights)
        with torch.inference_mode():
            expected = local.net(torch.from_numpy(windows)).numpy()
    np.testing.assert_allclose(scores, expected, atol=1e-4, rtol=1e-4)
    if os.getenv("UE5_LANE_FORK_WEIGHTS"):
        lane = engine.lane_fork()
        reference = ForkDetector()
        assert lane.digest == reference.digest
        assert lane.match_batch([pil]) == reference.match_batch([pil])
        assert json.dumps(lane.source_hits(pil), sort_keys=True) == json.dumps(reference.source_hits(pil), sort_keys=True)
        if reference.topology is not None:
            np.testing.assert_allclose(lane.heatmaps(pil), infer(reference,pil), atol=1e-5)
    if os.environ.get("UE5_GND_TRIAL") == "1":
        labels = [k for k,v in catalog().items() if v["trial"]]
        result = engine.road_paint(labels).match([pil])
        assert json.dumps(result, sort_keys=True) == json.dumps(RoadPaint(labels).match([pil]), sort_keys=True)
    if core.manifest()["specialists"]["unet"]["identity"][1]:
        mask = engine.marking_mask(image)
        rgb = cv2.resize(image, (512,288), interpolation=cv2.INTER_AREA)[:,:,::-1]
        x = (rgb.astype(np.float32)/255. - .45)/.25
        with torch.inference_mode():
            y = load_unet("cpu")(torch.from_numpy(x.transpose(2,0,1).copy())[None])
        expected = cv2.resize(y.argmax(1)[0].byte().numpy(), (640,360), interpolation=cv2.INTER_NEAREST)
        np.testing.assert_array_equal(mask, expected)
    print("specialist parity", engine.rpc.call("health")[0]["counts"], flush=True)


def run():
    if os.getenv("CUDA_VISIBLE_DEVICES") != "-1" or os.getenv("PERCEPTION_CPU_REPLAY") != "1":
        raise RuntimeError("requires explicit CPU-only isolation")
    import perception_runtime
    with tempfile.TemporaryDirectory(dir="/dev/shm", prefix="perception-rc.") as temp:
        sock = perception_runtime.bind(temp)
        cli = [sys.executable, "-B", str(TOOLS/"perception_runtime.py"), "--runtime", temp]
        service = subprocess.Popen([*cli,"serve"], cwd=TOOLS)
        try:
            for _ in range(200):
                if service.poll() is not None:
                    raise RuntimeError("engine startup failed")
                if sock.is_socket():
                    break
                time.sleep(.1)
            subprocess.run([*cli, "health"], check=True)
            compare_specialists()
            subprocess.run([*cli, "run", sys.executable, "-Bu", str(ROOT/"tests/replay_shared_cpu.py")],
                           cwd=TOOLS, check=True)
            if len(sys.argv) > 1:
                subprocess.run([*cli, "run", sys.executable, "-Bu", str(TOOLS/"replay_bump_cases.py"),
                                *sys.argv[1:]], cwd=TOOLS, check=True)
        finally:
            service.terminate()
            service.wait(30)


if __name__ == "__main__":
    run()
