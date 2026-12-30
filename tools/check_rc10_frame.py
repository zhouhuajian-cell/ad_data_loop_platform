"""Read real candidates under both nonblocking GPU leases. No task writes."""
import fcntl
import json
import os
import sys
from contextlib import ExitStack
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scene/tools"))
import rc10_frame as route
from PIL import Image

route.isolate()
settings = json.loads(Path("/opt/ue5_synth/dashboard/scene_panel.json").read_bytes())
os.environ.update(SCENE_HUB_REGISTRY=settings["registry"], SCENE_HUB_SHA256=settings["pin"])
src = Path(sys.argv[1])
rows = json.loads((src / "rows.json").read_bytes())[:4]
cfg = json.loads((src / "config.json").read_bytes())
cfg.update(tsr_route=route.contract())
assert route.countries.threshold("RO", json.loads(route.RULES.read_bytes())) == .89
with ExitStack() as stack:
    for name in ("/data/avsynth/state/clip_flow/.mining.lock", "/data/render_hybrid/.objtask.lock"):
        f = stack.enter_context(open(name, "r+"))
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    detector = stack.enter_context(route.frame_signs(cfg))
    hits = detector.match_frames([(Image.open(r["path"]).convert("RGB"), r) for r in rows])
    print(str(hits)[:550])
    assert detector.stats["primary"] == detector.stats["checked"] > 0
    assert all(h["cut"] == .89 and not h["qc3_check"]["unavailable"] for hs in hits for h in hs)
    print("PASS")
