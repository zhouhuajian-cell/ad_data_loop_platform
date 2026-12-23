"""Offline release check. Never changes a running service, job, or model."""
import argparse
import json
from pathlib import Path

import perception_pipeline as core
from production_perception import INTEGRATION_RELEASE


def verify(require_models=False, probe=False):
    from bump_region import VERSION as fusion
    from perception_learning import VERSION as learner
    from perception_validation import VERSION as evaluation
    from perception_scenarios import VERSION as scenarios
    from incremental_training import VERSION as training
    versions=json.loads((Path(__file__).resolve().parents[1]/"dashboard"/"release_versions.json").read_bytes())["versions"]
    if ("perception-"+versions["perception"] != core.RELEASE
            or versions["production_perception"] != INTEGRATION_RELEASE
            or versions["perception_learning"] != learner
            or versions["incremental_training"] != training
            or versions["perception_evaluation"] != evaluation
            or versions["perception_scenarios"] != scenarios
            or "bump-fusion-"+versions["bump_fusion"] != fusion):
        raise ValueError("perception release metadata mismatch")
    snapshot=core.manifest()
    missing=[name for name,digest in snapshot["code"].items() if not digest]
    if missing:
        raise ValueError("missing code: "+", ".join(missing))
    if require_models:
        core.validate_profile()
        import importlib.util
        for package in ("torch","transformers","ultralytics","sahi","cv2","faiss"):
            if importlib.util.find_spec(package) is None:
                raise RuntimeError("missing dependency: "+package)
        missing=[]
        for name in (core.OBJECT_MODEL,core.SIGN_MODEL,core.WORLD,core.WORLD_SMALL,
                     core.ROAD_MODEL,core.SIGLIP,core.CLIP,core.POSE,core.GROUND,core.DINO):
            files=[Path(path) for path,size,_ in snapshot["artifacts"][name] if size]
            if not any(f.suffix in (".safetensors",".pt",".bin") for f in files):
                missing.append(name)
        router = snapshot["artifacts"]["bump_router"]
        if len(router) != 2 or not all(size for _, size, _ in router):
            missing.append("bump_router")
        if missing:
            raise ValueError("missing model weights: "+", ".join(missing))
    if probe:
        import perception_rpc as rpc
        if not rpc.endpoint():
            raise ValueError("missing private socket")
        info,_=rpc.call("health")
        if info.get("manifest")!=snapshot:
            raise ValueError("service and consumer manifests differ")
    return dict(release=core.RELEASE,build=core.release_id(),protocol=core.PROTOCOL,
                capabilities=list(snapshot["capabilities"]), assets=sorted(k for k,v in snapshot["specialists"].items() if v["identity"][1]),
                components=len(snapshot["code"]),models_checked=require_models,service_checked=probe)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models",action="store_true")
    parser.add_argument("--service",action="store_true")
    args=parser.parse_args()
    print(json.dumps(verify(args.models,args.service)))
