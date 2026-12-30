"""Build a TSR-only release from the running SDK, with no change to old workers."""
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
PANEL = Path("/opt/ue5_synth/dashboard")
LIVE = PANEL.parent / "tools"
RELEASE = BASE / "scene"
T = RELEASE / "tools"
PIN = PANEL / "rc10_frame_pin.json"
SDK = PANEL / "scene_panel.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def patch(src, dest, *pairs):
    text = src.read_text()
    for old, new in pairs:
        if text.count(old) != 1:
            raise ValueError(old)
        text = text.replace(old, new)
    compile(text, str(dest), "exec")
    dest.write_text(text)


def stage():
    if PIN.exists() or (BASE / "after.py").exists():
        raise RuntimeError("use a fresh staging directory, never overwrite a release")
    config = json.loads(SDK.read_bytes())
    original = Path(config["release"]) / "tools"
    if config["files"]["frame_screen.py"] != "5e76b36c0f9a7bacf3d362d5f0542adb8e1e3187f85dccd8c0c09bbe1407545c":
        raise ValueError("unexpected frame SDK")
    T.mkdir(parents=True, exist_ok=True)
    for name, pin in config["files"].items():
        if sha(original / name) != pin:
            raise ValueError(name)
        shutil.copy2(original / name, T / name)
    for name in ("rc10m_infer.py", "rc10m_countries.py", "tsr_qc3_cpu.py"):
        shutil.copy2(LIVE / name, T / name)
    for name in ("rc10_frame.py", "rc10_frame_gpu.py"):
        shutil.copy2(BASE / name, T / name)
    shutil.copy2(PANEL / "static/tsr-loop/countries.json", T / "rc10_countries.json")
    patch(original / "frame_screen.py", T / "frame_screen.py",
          ("import base64,", "import rc10_frame\nimport base64,"),
          ("    expected=tsr_mining.contract()", "    expected=rc10_frame.contract()"),
          ("            from scene_adapter import frame_signs", "            from rc10_frame import frame_signs"),
          ("        from perception_engine import traffic_sign_miner", "        if signs is None: raise RuntimeError('missing RC10M worker')"),
          ('cfg.update(policy=tsr_mining.VERSION,detector="tsr_sign.pt",',
           'cfg.update(policy=rc10_frame.VERSION,detector=rc10_frame.VERSION,'),
          ("core.SIGN_MODEL,core.WORLD,core.GROUND,core.SIGLIP,core.POSE", "*rc10_frame.WEIGHTS"),
          ("matcher=signs or traffic_sign_miner(cfg)", "matcher=signs"),
          ("matches=matcher.match(images) if matcher is not None else [[] for _ in images]",
           "if signs is not None:\n                    matches=signs.match_frames(pending)\n                    status['tsr_stats']=dict(signs.stats)\n                else:\n                    matches=matcher.match(images) if matcher is not None else [[] for _ in images]"),
          ("cfg.update(tsr_route=tsr_mining.contract()", "cfg.update(tsr_route=rc10_frame.contract()"),
          ('policy=tsr_mining.VERSION,detector="tsr_sign.pt",',
           'policy=rc10_frame.VERSION,detector=rc10_frame.VERSION,reuse_tags=False,'),
          ('        if action=="export":\n            package(folder,cfg,s)',
           '        if cfg.get("tsr_route") and action!="export": rc10_frame.isolate()\n        if action=="export":\n            package(folder,cfg,s)'))
    patch(original / "scene_adapter.py", T / "scene_adapter.py",
          ('                if role=="production" and op=="tsr":', '''                if role=="production" and op=="rc10_condition":
                    import perception_engine
                    from PIL import Image
                    if signs is None:
                        signs=perception_engine.verifier()
                    value=signs.verify(Image.fromarray(arrays[0]),msg["params"]["prompt"])
                    rpc.send(pipe,dict(accepted=bool(value>=.65)))
                    continue
                if role=="production" and op=="tsr":'''))
    entry = PANEL / "scene_panel.py"
    if sha(entry) != "d6ac0841f7594657341b664807edcbec7c99c5fdee73cd39bb3cf79dfb34a062":
        raise ValueError("unexpected panel SDK")
    shutil.copy2(entry, BASE / "before.py")
    patch(entry, BASE / "after.py", ('    tools=Path(config["release"])/"tools"', '''    if inner:
        import re
        rc=json.loads(CONFIG.with_name("rc10_frame_pin.json").read_bytes())
        use_new=inner.get("action")=="search" and rc["enabled"]
        if inner.get("action") in ("resume","continue_remaining"):
            key=str(inner.get("id",""))
            if not re.fullmatch("[0-9a-f]{32}",key):
                raise ValueError("bad job id")
            job=Path(os.environ["CLIP_FLOW_DIR"]).parent/"frame_screen"/key/"config.json"
            use_new=json.loads(job.read_bytes()).get("tsr_route",{}).get("policy")==rc["policy"]
        if use_new:
            if rc["registry"]!=config["pin"]:
                raise RuntimeError("TSR hub changed")
            config=dict(config,release=rc["release"],files=rc["files"])
    tools=Path(config["release"])/"tools"'''))
    sys.path.insert(0, str(T))
    import rc10_frame
    files = {str(f.relative_to(T)): sha(f) for f in T.rglob("*") if f.is_file()}
    pin = dict(enabled=True, policy=rc10_frame.VERSION, files=files, release=str(RELEASE),
               registry=config["pin"], route=rc10_frame.contract())
    (BASE / "pin.json").write_text(json.dumps(pin, indent=2))
    print(pin["route"], len(files))


def install():
    entry = PANEL / "scene_panel.py"
    if sha(entry) != sha(BASE / "before.py") or PIN.exists():
        raise RuntimeError("already installed or changed")
    pin = json.loads((BASE / "pin.json").read_bytes())
    for name, digest in pin["files"].items():
        if sha(T / name) != digest:
            raise RuntimeError(name)
    shutil.copy2(BASE / "pin.json", PIN)
    shutil.copy2(BASE / "after.py", BASE / "next.py")
    os.replace(BASE / "next.py", entry)


if __name__ == "__main__":
    {"stage": stage, "install": install}[sys.argv[1]]()
